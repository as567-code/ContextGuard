"""Seed the corpus without Redis/RQ (local Windows setup, no Docker).

Same as ``scripts/seed.py`` but calls the ingestion job body in-process instead
of enqueueing it on RQ (RQ workers need ``fork`` and do not run on Windows).
Needs Postgres+pgvector at DATABASE_URL and Ollama at OLLAMA_BASE_URL.
"""

from __future__ import annotations

from contextguard.db.evidence import create_evidence_schema
from contextguard.jobs.ingest import ingest_chunks
from contextguard.retrieval.chunking import FixedSizeChunker, chunk_corpus
from contextguard.retrieval.store import create_schema, get_engine
from contextguard_eval_harness.corpus import load_corpus
from sqlalchemy import text


def main() -> None:
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    create_schema(engine)
    create_evidence_schema(engine)

    documents = list(load_corpus())
    chunks = chunk_corpus(documents, FixedSizeChunker())
    print(f"seed: ingesting {len(chunks)} chunks from {len(documents)} documents")
    result = ingest_chunks(chunks, engine=engine)
    print(f"seed: wrote {result.chunks_written} chunks")
    for classification, count in sorted(result.by_classification.items()):
        print(f"  {classification:<13} {count}")


if __name__ == "__main__":
    main()
