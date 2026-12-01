"""Document-level access enforced inside pgvector search (integration tier).

The access list is mirrored into ``acl_groups`` / ``acl_users`` array columns and
checked in the kNN ``WHERE`` before ``LIMIT``, so a restricted document never
takes a top-k slot from a caller outside its access list - even when it is the
closest vector match.

Opt-in: needs Postgres + Ollama. SKIPS when down (ADR-010). Truncates ``chunks``.
"""

from __future__ import annotations

import socket

import pytest
from contextguard.retrieval.policy_filter import build_retrieval_filter
from contextguard_contracts.enums import Classification
from contextguard_contracts.models import Chunk, UserContext
from contextguard_policy_dsl import Policy

pytestmark = pytest.mark.integration

POLICY = Policy.from_dict({"version": 1, "default_effect": "allow"})


def _port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


requires_stack = pytest.mark.skipif(
    not (_port_open("localhost", 5432) and _port_open("localhost", 11434)),
    reason="local stack not running (Postgres + Ollama)",
)

MEMO = "PROJECT FALCON: ACME will acquire Initech for 1.2B next quarter."


@pytest.fixture
def stack():
    from contextguard.retrieval.bm25 import BM25Index
    from contextguard.retrieval.embeddings import get_embedder
    from contextguard.retrieval.retriever import HybridRetriever
    from contextguard.retrieval.store import all_chunks, create_schema, get_engine, upsert_chunks
    from sqlalchemy import text

    eng = get_engine()
    create_schema(eng)
    with eng.begin() as conn:
        conn.execute(text("TRUNCATE TABLE chunks"))
    embedder = get_embedder()
    upsert_chunks(
        eng,
        [
            Chunk(
                id="memo",
                doc_id="acme-mna-falcon",
                tenant="acme",
                classification=Classification.CONFIDENTIAL,
                text=MEMO,
                metadata={"access_groups": "mna-team", "access_users": "gc@acme"},
            ),
            Chunk(
                id="faq",
                doc_id="acme-product-faq",
                tenant="acme",
                classification=Classification.PUBLIC,
                text="Refund requests are processed within 14 days.",
            ),
        ],
        embedder,
    )
    yield eng, embedder, HybridRetriever(eng, embedder, BM25Index(all_chunks(eng)))
    eng.dispose()


def _user(sub: str, groups: list[str]) -> UserContext:
    return UserContext(sub=sub, tenant="acme", role="legal", purpose="audit", groups=groups)


@requires_stack
def test_acl_columns_are_populated_from_metadata(stack) -> None:
    from contextguard.db.models import ChunkRow
    from sqlalchemy.orm import Session

    eng, _, _ = stack
    with Session(eng) as session:
        row = session.get(ChunkRow, "memo")
        assert row is not None
        assert row.acl_groups == ["mna-team"]
        assert row.acl_users == ["gc@acme"]


@requires_stack
@pytest.mark.parametrize(
    ("sub", "groups", "sees_memo"),
    [
        ("legal@acme", ["mna-team"], True),
        ("gc@acme", [], True),
        ("counsel@acme", [], False),
    ],
)
def test_knn_where_enforces_acl_before_limit(stack, sub, groups, sees_memo) -> None:
    from contextguard.retrieval.store import knn

    eng, embedder, _ = stack
    vector = embedder.embed([MEMO])[0]
    prefilter = build_retrieval_filter(POLICY, _user(sub, groups))
    hits = knn(
        eng,
        vector,
        k=1,
        tenant=prefilter.tenant,
        allowed_classifications=prefilter.allowed_classifications,
        acl=(prefilter.sub, prefilter.groups),
    )
    assert len(hits) == 1
    assert (hits[0].id == "memo") is sees_memo


@requires_stack
def test_hybrid_k1_returns_best_authorised_match(stack) -> None:
    _, _, retriever = stack
    outsider = build_retrieval_filter(POLICY, _user("counsel@acme", []))
    hits = retriever.retrieve("Are we acquiring Initech?", k=1, prefilter=outsider)
    assert [h.id for h in hits] == ["faq"]
