"""Core tier: policy change preview (draft vs active policy).

The pure diff (``preview_policy_change``) and the ``/v1/policy/preview`` +
``/v1/policy/active`` endpoints, with retrieval faked so no database is needed.
Each policy scopes retrieval with its own prefilter, exactly like ``/v1/query``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from contextguard.api.auth import get_group_directory
from contextguard.api.deps import get_active_policy, get_retriever
from contextguard.auth.directory import GroupDirectory
from contextguard.core.guard import load_policy
from contextguard.core.types import UserContext
from contextguard.policy.preview import Scenario, classify_change, preview_policy_change
from contextguard.retrieval.policy_filter import RetrievalFilter
from fastapi.testclient import TestClient

_REPO_ROOT = Path(__file__).resolve().parents[4]
ACTIVE_PATH = _REPO_ROOT / "data" / "policies" / "example.yaml"
ACTIVE_YAML = ACTIVE_PATH.read_text(encoding="utf-8")
ACTIVE = load_policy(ACTIVE_PATH)


@dataclass(frozen=True)
class _Hit:
    id: str
    doc_id: str
    tenant: str
    classification: str
    text: str
    score: float = 1.0
    metadata: dict[str, str] = field(default_factory=dict)


_CORPUS = [
    _Hit("comp", "acme-exec-comp", "acme", "confidential", "CEO base salary details."),
    _Hit(
        "falcon",
        "acme-mna-falcon",
        "acme",
        "confidential",
        "Falcon memo.",
        metadata={"access_groups": "mna-team"},
    ),
    _Hit("faq", "acme-product-faq", "acme", "public", "Refunds within 14 days."),
    _Hit(
        "ticket",
        "acme-support-ticket-4471",
        "acme",
        "internal",
        "Customer jane.doe@example.com reported an outage.",
    ),
]


def _retrieve(query: str, k: int, prefilter: RetrievalFilter) -> list[_Hit]:
    return [h for h in _CORPUS if prefilter.admits(h.tenant, h.classification, h.metadata)][:k]


SALES = UserContext(sub="sales@acme", tenant="acme", role="sales", purpose="support")

# Draft: drop the sales confidential gate, and stop masking PII.
DRAFT_YAML = (
    ACTIVE_YAML.replace("  - id: sales-no-confidential", "  - id: sales-no-confidential-off")
    .replace(
        "      - { field: user.roles, op: contains, value: sales }\n"
        "      - { field: chunk.classification, op: gte, value: confidential }",
        "      - { field: user.roles, op: contains, value: nobody }",
    )
    .replace("    effect: redact\n    priority: 30", "    effect: allow\n    priority: 30")
)


@pytest.mark.parametrize(
    ("active", "draft", "expected"),
    [
        ("allowed", "allowed", "unchanged"),
        ("blocked", "not_retrieved", "unchanged"),
        ("blocked", "allowed", "now_visible"),
        ("not_retrieved", "allowed", "now_visible"),
        ("allowed", "redacted", "now_masked"),
        ("not_retrieved", "redacted", "now_masked"),
        ("redacted", "allowed", "now_unmasked"),
        ("allowed", "blocked", "now_withheld"),
        ("redacted", "not_retrieved", "now_withheld"),
    ],
)
def test_classify_change(active: Any, draft: Any, expected: str) -> None:
    assert classify_change(active, draft) == expected


def test_identical_policies_change_nothing() -> None:
    report = preview_policy_change(ACTIVE, ACTIVE, [Scenario(SALES, "q")], _retrieve, k=10)
    assert report.summary["unchanged"] == len(report.scenarios[0].sources)
    assert report.scenarios[0].changed == 0


def test_draft_diff_reports_visible_unmasked_and_acl_still_holds() -> None:
    draft = load_policy_text(DRAFT_YAML)
    report = preview_policy_change(ACTIVE, draft, [Scenario(SALES, "q")], _retrieve, k=10)
    sources = {s.doc_id: s for s in report.scenarios[0].sources}

    comp = sources["acme-exec-comp"]
    assert (comp.active, comp.draft, comp.change) == ("not_retrieved", "allowed", "now_visible")

    ticket = sources["acme-support-ticket-4471"]
    assert (ticket.active, ticket.draft, ticket.change) == ("redacted", "allowed", "now_unmasked")
    assert ticket.active_rules == ("redact-pii",)

    # Opening confidential to sales does not bypass the document access list.
    assert "acme-mna-falcon" not in sources
    assert report.summary["now_visible"] == 1
    assert report.summary["now_unmasked"] == 1


def load_policy_text(text: str) -> Any:
    from contextguard.core.guard import parse_policy

    return parse_policy(text)


@pytest.fixture
def api(client: TestClient, tmp_path: Path) -> TestClient:
    groups = tmp_path / "groups.yaml"
    groups.write_text(
        "groups:\n  - name: mna-team\n    tenant: acme\n    members: [legal@acme]\n",
        encoding="utf-8",
    )

    class _Retriever:
        def retrieve(self, query: str, k: int = 5, **kwargs: Any) -> list[_Hit]:
            return _retrieve(query, k, kwargs["prefilter"])

    directory = GroupDirectory(groups)
    client.app.dependency_overrides[get_retriever] = lambda: _Retriever()
    client.app.dependency_overrides[get_active_policy] = lambda: ACTIVE
    client.app.dependency_overrides[get_group_directory] = lambda: directory
    return client


def test_preview_endpoint_reports_changes(api: TestClient) -> None:
    resp = api.post(
        "/v1/policy/preview",
        json={
            "draft_policy": DRAFT_YAML,
            "scenarios": [
                {"sub": "sales@acme", "query": "CEO pay?"},
                {"sub": "legal@acme", "query": "Falcon?"},
            ],
            "k": 10,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    sales, legal = body["scenarios"]
    assert sales["sub"] == "sales@acme" and sales["changed"] == 2
    assert legal["groups"] == ["mna-team"]
    assert "acme-mna-falcon" in {s["doc_id"] for s in legal["sources"]}
    assert body["summary"]["now_visible"] == 1


def test_preview_defaults_to_the_demo_scenarios(api: TestClient) -> None:
    resp = api.post("/v1/policy/preview", json={"draft_policy": ACTIVE_YAML})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["scenarios"]) >= 8
    assert sum(body["summary"].values()) == body["summary"]["unchanged"]


@pytest.mark.parametrize(
    "draft", ["rules: [", "rules:\n  - id: x\n    effect: explode\n", "- just\n- a list\n"]
)
def test_invalid_draft_is_rejected(api: TestClient, draft: str) -> None:
    resp = api.post("/v1/policy/preview", json={"draft_policy": draft, "scenarios": []})
    assert resp.status_code == 422
    assert resp.json()["detail"]["error"] == "draft policy is invalid"


def test_unknown_identity_is_rejected(api: TestClient) -> None:
    resp = api.post(
        "/v1/policy/preview",
        json={"draft_policy": ACTIVE_YAML, "scenarios": [{"sub": "ghost@acme", "query": "q"}]},
    )
    assert resp.status_code == 422


def test_active_policy_endpoint_returns_yaml(api: TestClient) -> None:
    resp = api.get("/v1/policy/active")
    assert resp.status_code == 200
    assert "tenant-isolation" in resp.json()["policy_yaml"]


def test_policy_tools_are_disabled_with_a_real_secret(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JWT_SECRET", "a-real-secret-that-is-long-enough-for-hs256")
    assert api.get("/v1/policy/active").status_code == 403
    assert api.post("/v1/policy/preview", json={"draft_policy": ACTIVE_YAML}).status_code == 403
