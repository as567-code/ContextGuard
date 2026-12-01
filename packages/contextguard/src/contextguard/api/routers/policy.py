"""Policy endpoints: read the active policy and preview a draft change.

``GET /v1/policy/active`` returns the active policy YAML so the dashboard editor
starts from what is actually enforced. ``POST /v1/policy/preview`` runs demo
identities x questions through the active policy and a draft, and reports which
sources would become visible, masked, or withheld - before anyone publishes.

Both are operator tooling over the whole corpus (every tenant), so - like the
other dev tools - they are **disabled whenever a real ``JWT_SECRET`` is
configured**. A production deployment would put them behind an admin role.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from contextguard_policy_dsl import Policy
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from contextguard.api.auth import get_group_directory, with_groups
from contextguard.api.deps import active_policy_path, get_active_policy, get_retriever
from contextguard.api.routers.dev import _dev_minting_enabled, _load_identities
from contextguard.auth.directory import GroupDirectory
from contextguard.core.guard import parse_policy
from contextguard.policy.preview import Scenario, preview_policy_change
from contextguard.retrieval.policy_filter import RetrievalFilter

router = APIRouter(tags=["policy"])

_DEFAULT_SCENARIOS_PATH = "data/eval/preview_scenarios.yaml"

SourceStatus = Literal["allowed", "redacted", "blocked", "not_retrieved"]
ChangeKind = Literal["unchanged", "now_visible", "now_masked", "now_unmasked", "now_withheld"]


class ActivePolicyResponse(BaseModel):
    """The policy the API currently enforces."""

    path: str
    policy_yaml: str


class PreviewScenarioIn(BaseModel):
    """One identity (a ``sub`` from data/users.yaml) asking one question."""

    sub: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)


class PolicyPreviewRequest(BaseModel):
    """A draft policy (YAML text) to compare against the active one."""

    draft_policy: str = Field(..., min_length=1, description="Draft policy as YAML text.")
    scenarios: list[PreviewScenarioIn] | None = Field(
        default=None,
        description="Identities x questions to replay; defaults to the demo scenario set.",
    )
    k: int = Field(default=5, ge=1, le=50)


class PreviewSource(BaseModel):
    """One source and its outcome under each policy."""

    chunk_id: str
    doc_id: str
    tenant: str
    classification: str
    active: SourceStatus
    draft: SourceStatus
    active_rules: list[str]
    draft_rules: list[str]
    change: ChangeKind


class PreviewScenarioResult(BaseModel):
    sub: str
    tenant: str
    role: str
    groups: list[str]
    query: str
    changed: int
    sources: list[PreviewSource]


class PolicyPreviewResponse(BaseModel):
    """Per-scenario diffs plus totals per change kind."""

    active_policy_path: str
    k: int
    summary: dict[str, int]
    scenarios: list[PreviewScenarioResult]


def _require_tools_enabled() -> None:
    if not _dev_minting_enabled():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "policy tools are disabled (JWT_SECRET is configured)"},
        )


def _default_scenarios() -> list[PreviewScenarioIn]:
    path = Path(os.getenv("PREVIEW_SCENARIOS_PATH", _DEFAULT_SCENARIOS_PATH))
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [PreviewScenarioIn(**entry) for entry in raw.get("scenarios", [])]


@router.get(
    "/v1/policy/active",
    response_model=ActivePolicyResponse,
    dependencies=[Depends(_require_tools_enabled)],
)
def active_policy() -> ActivePolicyResponse:
    """Return the active policy YAML (dev/operator tooling)."""
    path = active_policy_path()
    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": f"no active policy file at {path}"},
        )
    return ActivePolicyResponse(path=str(path), policy_yaml=path.read_text(encoding="utf-8"))


@router.post(
    "/v1/policy/preview",
    response_model=PolicyPreviewResponse,
    dependencies=[Depends(_require_tools_enabled)],
)
def preview(
    request: PolicyPreviewRequest,
    active: Policy | None = Depends(get_active_policy),
    retriever: Any = Depends(get_retriever),
    directory: GroupDirectory = Depends(get_group_directory),
) -> PolicyPreviewResponse:
    """Replay scenarios through the active and draft policies; no model call."""
    if active is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "active policy unavailable"},
        )
    try:
        draft = parse_policy(request.draft_policy)
    except (ValueError, yaml.YAMLError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"error": "draft policy is invalid", "cause": str(exc)},
        ) from exc

    identities = _load_identities()
    scenarios: list[Scenario] = []
    for entry in request.scenarios if request.scenarios is not None else _default_scenarios():
        user = identities.get(entry.sub)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"error": f"unknown identity {entry.sub!r}"},
            )
        scenarios.append(Scenario(user=with_groups(user, directory), query=entry.query))

    def retrieve(query: str, k: int, prefilter: RetrievalFilter) -> list[Any]:
        return list(retriever.retrieve(query, k=k, prefilter=prefilter))

    try:
        report = preview_policy_change(active, draft, scenarios, retrieve, k=request.k)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "retrieval unavailable", "cause": str(exc)},
        ) from exc

    return PolicyPreviewResponse(
        active_policy_path=str(active_policy_path()),
        k=request.k,
        summary=report.summary,
        scenarios=[
            PreviewScenarioResult(
                sub=diff.scenario.user.sub,
                tenant=diff.scenario.user.tenant,
                role=diff.scenario.user.role,
                groups=list(diff.scenario.user.groups),
                query=diff.scenario.query,
                changed=diff.changed,
                sources=[
                    PreviewSource(
                        chunk_id=s.chunk_id,
                        doc_id=s.doc_id,
                        tenant=s.tenant,
                        classification=s.classification,
                        active=s.active,
                        draft=s.draft,
                        active_rules=list(s.active_rules),
                        draft_rules=list(s.draft_rules),
                        change=s.change,
                    )
                    for s in diff.sources
                ],
            )
            for diff in report.scenarios
        ],
    )


__all__ = ["router"]
