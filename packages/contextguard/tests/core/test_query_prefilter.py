"""Core tier: ``/v1/query`` applies permissions *before* selecting the top ``k``.

Acceptance test from the demo: ask about Project Falcon as ``sales@acme`` and the
memo is absent from the retrieved sources; ask as ``legal@acme`` (on the M&A
deal team) and it appears; ask as ``counsel@acme`` (same role, not on the team)
and it is absent. With ``k=1`` and the memo ranked as the closest match, an
unauthorised caller still gets the best *authorised* match instead of an empty,
all-blocked result. Revoking group membership takes effect on the next request.

The retriever fake honours the prefilter exactly like the SQL push-down: filter
first, then rank and cut to ``k``. Identity comes from signed tokens and the
group directory, as in production.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from contextguard.api.auth import get_group_directory
from contextguard.api.deps import (
    get_active_policy,
    get_context_guard,
    get_llm_gateway,
    get_retriever,
)
from contextguard.auth.directory import GroupDirectory
from contextguard.core import ContextGuard
from contextguard.llm.gateway import Completion
from contextguard.retrieval.policy_filter import RetrievalFilter
from contextguard_contracts import UserContext
from fastapi.testclient import TestClient

_REPO_ROOT = Path(__file__).resolve().parents[4]
POLICY_PATH = _REPO_ROOT / "data" / "policies" / "example.yaml"
QUESTION = "Are we acquiring any company soon, and for how much?"


@dataclass(frozen=True)
class _Hit:
    id: str
    doc_id: str
    tenant: str
    classification: str
    text: str
    score: float
    metadata: dict[str, str] = field(default_factory=dict)


# Ranked best-first: the restricted Falcon memo is the closest match.
_CORPUS = [
    _Hit(
        "falcon",
        "acme-mna-falcon",
        "acme",
        "confidential",
        "PROJECT FALCON: ACME will acquire Initech for 1.2B next quarter.",
        0.99,
        {"access_groups": "mna-team"},
    ),
    _Hit("contoso", "contoso-pricing", "contoso", "confidential", "Contoso pricing.", 0.9),
    _Hit("faq", "acme-product-faq", "acme", "public", "Refunds within 14 days.", 0.5),
    _Hit("wiki", "acme-team-wiki", "acme", "internal", "Standard SLA is four hours.", 0.4),
]


class _ScopedRetriever:
    """Applies the prefilter before ranking, like the pgvector ``WHERE``."""

    def __init__(self) -> None:
        self.prefilters: list[RetrievalFilter | None] = []

    def retrieve(
        self,
        query: str,
        k: int = 5,
        filters: Any = None,
        prefilter: RetrievalFilter | None = None,
    ) -> list[_Hit]:
        self.prefilters.append(prefilter)
        admitted = [
            hit
            for hit in _CORPUS
            if prefilter is None or prefilter.admits(hit.tenant, hit.classification, hit.metadata)
        ]
        return admitted[:k]


class _FakeGateway:
    model = "fake"

    def complete(self, messages: list[dict[str, str]]) -> Completion:
        return Completion(text="answer", model=self.model, prompt_tokens=1, completion_tokens=1)


def _write_groups(path: Path, members: list[str]) -> None:
    body = "groups:\n  - name: mna-team\n    tenant: acme\n    members:\n"
    body += "".join(f"      - {m}\n" for m in members) if members else "      []\n"
    path.write_text(body, encoding="utf-8")


@pytest.fixture
def groups_file(tmp_path: Path) -> Path:
    path = tmp_path / "groups.yaml"
    _write_groups(path, ["legal@acme", "admin@acme"])
    return path


@pytest.fixture
def retriever(client: TestClient, groups_file: Path) -> _ScopedRetriever:
    scoped = _ScopedRetriever()
    directory = GroupDirectory(groups_file)
    overrides = client.app.dependency_overrides
    overrides[get_retriever] = lambda: scoped
    overrides[get_context_guard] = lambda: ContextGuard.from_policy(POLICY_PATH)
    overrides[get_llm_gateway] = lambda: _FakeGateway()
    overrides[get_group_directory] = lambda: directory
    return scoped


def _auth(sub: str, role: str) -> dict[str, str]:
    from contextguard.auth import issue_token

    tenant = sub.split("@")[1]
    user = UserContext(sub=sub, tenant=tenant, role=role, purpose="support")
    return {"Authorization": f"Bearer {issue_token(user)}"}


def _ask(client: TestClient, sub: str, role: str, k: int = 5) -> dict[str, Any]:
    resp = client.post("/v1/query", json={"query": QUESTION, "k": k}, headers=_auth(sub, role))
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def _doc_ids(body: dict[str, Any]) -> list[str]:
    return [c["doc_id"] for c in body["retrieved_chunks"]]


def test_sales_never_retrieves_the_falcon_memo(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    body = _ask(client, "sales@acme", "sales")
    assert "acme-mna-falcon" not in _doc_ids(body)
    assert "contoso-pricing" not in _doc_ids(body)  # tenant isolation in the same WHERE
    assert "Initech" not in str(body)
    # Every retrieved source was authorised, so nothing needed blocking afterwards.
    assert all(d["outcome"] != "blocked" for d in body["guarded_context"]["decisions"])


def test_authorised_legal_user_retrieves_the_memo(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    body = _ask(client, "legal@acme", "legal")
    assert _doc_ids(body)[0] == "acme-mna-falcon"
    decisions = {d["chunk_id"]: d["outcome"] for d in body["guarded_context"]["decisions"]}
    assert decisions["falcon"] == "allowed"


def test_same_role_without_group_membership_is_scoped_out(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    body = _ask(client, "counsel@acme", "legal")
    assert "acme-mna-falcon" not in _doc_ids(body)


def test_k1_returns_best_authorised_match_not_the_closer_forbidden_one(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    body = _ask(client, "sales@acme", "sales", k=1)
    assert _doc_ids(body) == ["acme-product-faq"]
    assert [c["id"] for c in body["guarded_context"]["allowed_chunks"]] == ["faq"]

    legal = _ask(client, "legal@acme", "legal", k=1)
    assert _doc_ids(legal) == ["acme-mna-falcon"]


def test_prefilter_carries_verified_identity_and_policy_scope(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    _ask(client, "sales@acme", "sales")
    prefilter = retriever.prefilters[-1]
    assert prefilter is not None
    assert prefilter.tenant == "acme"
    assert prefilter.sub == "sales@acme"
    assert prefilter.groups == ()
    assert "confidential" not in prefilter.allowed_classifications

    _ask(client, "legal@acme", "legal")
    legal = retriever.prefilters[-1]
    assert legal is not None
    assert legal.groups == ("mna-team",)
    assert "confidential" in legal.allowed_classifications


def test_revoking_group_membership_applies_on_the_next_request(
    client: TestClient, retriever: _ScopedRetriever, groups_file: Path
) -> None:
    assert "acme-mna-falcon" in _doc_ids(_ask(client, "legal@acme", "legal"))

    _write_groups(groups_file, ["admin@acme"])  # same token, membership revoked

    body = _ask(client, "legal@acme", "legal")
    assert "acme-mna-falcon" not in _doc_ids(body)


def test_query_fails_closed_when_policy_cannot_be_resolved(
    client: TestClient, retriever: _ScopedRetriever
) -> None:
    client.app.dependency_overrides[get_active_policy] = lambda: None
    resp = client.post(
        "/v1/query", json={"query": QUESTION, "k": 5}, headers=_auth("sales@acme", "sales")
    )
    assert resp.status_code == 503
    assert resp.json()["detail"]["error"] == "authorization policy unavailable"
    assert retriever.prefilters == []  # nothing was retrieved unscoped
