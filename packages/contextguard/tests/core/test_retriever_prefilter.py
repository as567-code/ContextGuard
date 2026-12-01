"""Core tier: the BM25 half applies the prefilter *before* taking its candidates.

Previously the keyword half took its top ``candidates`` and filtered afterwards,
so unauthorised keyword matches could crowd out authorised ones. The dense half
is stubbed (no database), isolating the keyword path.
"""

from __future__ import annotations

from typing import Any

import pytest
from contextguard.core.types import Chunk, Classification
from contextguard.retrieval import retriever as retriever_module
from contextguard.retrieval.bm25 import BM25Index
from contextguard.retrieval.policy_filter import RetrievalFilter
from contextguard.retrieval.retriever import HybridRetriever


class _Embedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] for _ in texts]


def _chunk(cid: str, text: str, **kwargs: Any) -> Chunk:
    return Chunk(
        id=cid,
        doc_id=f"doc-{cid}",
        tenant=kwargs.get("tenant", "acme"),
        classification=kwargs.get("classification", Classification.INTERNAL),
        text=text,
        metadata=kwargs.get("metadata", {}),
    )


# "falcon" scores highest for the query but is restricted to the M&A group.
CHUNKS = [
    _chunk("restricted", "falcon falcon falcon deal", metadata={"access_groups": "mna-team"}),
    _chunk("other-tenant", "falcon falcon deal", tenant="contoso"),
    _chunk("open", "falcon deal notes"),
]


@pytest.fixture
def retriever(monkeypatch: pytest.MonkeyPatch) -> HybridRetriever:
    calls: list[dict[str, Any]] = []

    def fake_knn(*args: Any, **kwargs: Any) -> list[Any]:
        calls.append(kwargs)
        return []

    monkeypatch.setattr(retriever_module, "knn", fake_knn)
    instance = HybridRetriever(None, _Embedder(), BM25Index(CHUNKS), candidates=1, alpha=0.5)  # type: ignore[arg-type]
    instance.knn_calls = calls  # type: ignore[attr-defined]
    return instance


def _filter(**kwargs: Any) -> RetrievalFilter:
    return RetrievalFilter(
        tenant="acme",
        allowed_classifications=("public", "internal", "confidential"),
        **kwargs,
    )


def test_keyword_half_filters_before_cutting_to_candidates(retriever: HybridRetriever) -> None:
    hits = retriever.retrieve("falcon deal", k=1, prefilter=_filter(sub="sales@acme"))
    assert [h.id for h in hits] == ["open"]


def test_group_member_gets_the_restricted_chunk(retriever: HybridRetriever) -> None:
    hits = retriever.retrieve(
        "falcon deal", k=1, prefilter=_filter(sub="legal@acme", groups=("mna-team",))
    )
    assert [h.id for h in hits] == ["restricted"]


def test_dense_half_receives_the_acl_scope(retriever: HybridRetriever) -> None:
    retriever.retrieve("falcon", k=1, prefilter=_filter(sub="legal@acme", groups=("mna-team",)))
    kwargs = retriever.knn_calls[-1]  # type: ignore[attr-defined]
    assert kwargs["tenant"] == "acme"
    assert kwargs["acl"] == ("legal@acme", ("mna-team",))


def test_without_prefilter_behaviour_is_unchanged(retriever: HybridRetriever) -> None:
    hits = retriever.retrieve("falcon deal", k=1)
    best_keyword_match = BM25Index(CHUNKS).search("falcon deal", k=1)[0][0]
    assert [h.id for h in hits] == [best_keyword_match]
    assert best_keyword_match != "open"  # unscoped search surfaces a forbidden chunk
    assert retriever.knn_calls[-1]["acl"] is None  # type: ignore[attr-defined]
