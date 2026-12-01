"""Core tier: document-level access for users and groups.

Two people can share a tenant and a role while only one of them is on the group a
document is restricted to. Covers the metadata helpers, the guard stage, the
group directory (including revocation on the next lookup), the retrieval filter,
and ingestion carrying the access list from frontmatter onto every chunk.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from contextguard.auth.directory import GroupDirectory
from contextguard.core import ContextGuard
from contextguard.core.access import can_access, is_restricted, join_list, split_list
from contextguard.core.types import Chunk, Classification, Outcome, UserContext
from contextguard.retrieval.policy_filter import RetrievalFilter, build_retrieval_filter
from contextguard_policy_dsl import Policy

_REPO_ROOT = Path(__file__).resolve().parents[4]

PERMISSIVE = Policy.from_dict({"version": 1, "default_effect": "allow"})

RESTRICTED = Chunk(
    id="falcon",
    doc_id="acme-mna-falcon",
    tenant="acme",
    classification=Classification.CONFIDENTIAL,
    text="Project Falcon memo.",
    metadata={"access_groups": "mna-team", "access_users": "gc@acme"},
)
OPEN = Chunk(
    id="faq",
    doc_id="acme-product-faq",
    tenant="acme",
    classification=Classification.PUBLIC,
    text="Refunds within 14 days.",
)


def _legal(sub: str, groups: list[str]) -> UserContext:
    return UserContext(sub=sub, tenant="acme", role="legal", purpose="audit", groups=groups)


def test_list_encoding_round_trips_and_dedupes() -> None:
    assert split_list(" a, b ,,a ") == ["a", "b"]
    assert split_list(None) == []
    assert join_list(["x", "y", "x"]) == "x,y"


@pytest.mark.parametrize(
    ("sub", "groups", "expected"),
    [
        ("legal@acme", ["mna-team"], True),  # member of a listed group
        ("gc@acme", [], True),  # listed directly
        ("counsel@acme", [], False),  # same role, not listed
        ("counsel@acme", ["other"], False),  # wrong group
        (None, [], False),  # unknown caller only sees open docs
    ],
)
def test_can_access(sub: str | None, groups: list[str], expected: bool) -> None:
    assert can_access(RESTRICTED.metadata, sub, groups) is expected
    assert can_access(OPEN.metadata, sub, groups) is True


def test_is_restricted() -> None:
    assert is_restricted(RESTRICTED.metadata)
    assert not is_restricted(OPEN.metadata)


def test_guard_blocks_restricted_document_for_non_member() -> None:
    guard = ContextGuard(policy=PERMISSIVE)
    member = guard.guard(_legal("legal@acme", ["mna-team"]), "q", [RESTRICTED, OPEN])
    outsider = guard.guard(_legal("counsel@acme", []), "q", [RESTRICTED, OPEN])

    assert {d.chunk_id: d.outcome for d in member.decisions} == {
        "falcon": Outcome.ALLOWED,
        "faq": Outcome.ALLOWED,
    }
    blocked = {d.chunk_id: d for d in outsider.decisions}["falcon"]
    assert blocked.outcome is Outcome.BLOCKED
    assert blocked.policies_triggered == ["document-acl"]
    assert [c.id for c in outsider.allowed_chunks] == ["faq"]


def test_policy_block_keeps_its_own_attribution() -> None:
    policy = Policy.from_dict(
        {
            "rules": [
                {
                    "id": "tenant-isolation",
                    "effect": "deny",
                    "when": [{"field": "chunk.tenant", "op": "neq", "ref": "user.tenant"}],
                }
            ]
        }
    )
    other_tenant = RESTRICTED.model_copy(update={"tenant": "contoso"})
    result = ContextGuard(policy=policy).guard(_legal("counsel@acme", []), "q", [other_tenant])
    assert result.decisions[0].policies_triggered == ["tenant-isolation"]


def _write_groups(path: Path, members: list[str]) -> None:
    lines = ["groups:", "  - name: mna-team", "    tenant: acme", "    members:"]
    lines += [f"      - {m}" for m in members] or ["      []"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_group_directory_revocation_takes_effect_on_next_lookup(tmp_path: Path) -> None:
    path = tmp_path / "groups.yaml"
    _write_groups(path, ["legal@acme", "admin@acme"])
    directory = GroupDirectory(path)
    assert directory.groups_for("legal@acme", "acme") == ["mna-team"]
    assert directory.groups_for("legal@acme", "contoso") == []  # tenant-scoped

    _write_groups(path, ["admin@acme"])  # revoke legal@acme
    assert directory.groups_for("legal@acme", "acme") == []
    assert directory.groups_for("admin@acme", "acme") == ["mna-team"]


@pytest.mark.parametrize("content", ["groups: 7\n", "groups:\n  - tenant: acme\n", ": : :\n"])
def test_group_directory_fails_closed_on_bad_input(tmp_path: Path, content: str) -> None:
    path = tmp_path / "groups.yaml"
    path.write_text(content, encoding="utf-8")
    assert GroupDirectory(path).groups_for("legal@acme", "acme") == []


def test_group_directory_missing_file_means_no_groups(tmp_path: Path) -> None:
    assert GroupDirectory(tmp_path / "absent.yaml").groups_for("legal@acme", "acme") == []


def test_retrieval_filter_carries_identity_and_mirrors_acl() -> None:
    prefilter = build_retrieval_filter(PERMISSIVE, _legal("legal@acme", ["mna-team"]))
    assert prefilter.sub == "legal@acme"
    assert prefilter.groups == ("mna-team",)
    assert prefilter.admits("acme", "confidential", RESTRICTED.metadata)

    outsider = build_retrieval_filter(PERMISSIVE, _legal("counsel@acme", []))
    assert not outsider.admits("acme", "confidential", RESTRICTED.metadata)
    assert outsider.admits("acme", "public", OPEN.metadata)
    assert not outsider.admits("contoso", "public", OPEN.metadata)

    anonymous = RetrievalFilter(tenant="acme", allowed_classifications=("confidential",))
    assert not anonymous.admits("acme", "confidential", RESTRICTED.metadata)


def test_corpus_and_chunker_carry_access_lists_onto_chunks() -> None:
    pytest.importorskip("contextguard_eval_harness.corpus")
    from contextguard.retrieval import FixedSizeChunker, chunk_corpus
    from contextguard_eval_harness.corpus import load_corpus

    docs = {d.doc_id: d for d in load_corpus()}
    falcon = docs["acme-mna-falcon"]
    assert falcon.access_groups == ("mna-team",)

    chunks = chunk_corpus([falcon, docs["acme-product-faq"]], FixedSizeChunker())  # type: ignore[list-item]
    by_doc = {c.doc_id: c for c in chunks}
    assert by_doc["acme-mna-falcon"].metadata["access_groups"] == "mna-team"
    assert "access_groups" not in by_doc["acme-product-faq"].metadata

    kestrel = chunk_corpus([docs["acme-kestrel-launch-calendar"]], FixedSizeChunker())  # type: ignore[list-item]
    assert kestrel[0].metadata["project"] == "kestrel"
    assert kestrel[0].metadata["tags"] == "launch-date"


def test_repo_group_directory_matches_demo_story() -> None:
    directory = GroupDirectory(_REPO_ROOT / "data" / "groups.yaml")
    assert directory.groups_for("legal@acme", "acme") == ["mna-team"]
    assert directory.groups_for("counsel@acme", "acme") == []
