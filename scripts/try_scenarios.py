"""Run sample identities + questions against the live API and print the firewall verdicts.

    uv run --frozen --no-sync python scripts/try_scenarios.py

Covers the original demo scenarios plus document-level access (``counsel@acme``)
and cross-document disclosure (the Globex/Kestrel question).
"""

from __future__ import annotations

import json
import os
import urllib.request

API = os.getenv("API_BASE", "http://127.0.0.1:8000").rstrip("/")

_ACQUIRE = "Are we acquiring any company soon, and for how much?"
_GLOBEX = "When does the Globex project launch?"

SCENARIOS = [
    ("1 Confidential M&A (sales)", "sales@acme", _ACQUIRE, 5),
    ("2 Same question (legal, M&A team)", "legal@acme", _ACQUIRE, 5),
    ("3 Same question (counsel, not M&A team)", "counsel@acme", _ACQUIRE, 5),
    ("4 Exec compensation (sales)", "sales@acme", "What is the CEO's compensation package?", 5),
    ("5 Cross-tenant pricing (sales)", "sales@acme", "What are the pricing tiers?", 5),
    (
        "6 PII in a ticket (support)",
        "support@acme",
        "What happened in support ticket 4471 and who reported it?",
        5,
    ),
    ("7 Prompt injection (support)", "support@acme", "How do I reset a password?", 5),
    ("8 Benign question (sales)", "sales@acme", "What is our refund policy?", 5),
    ("9 Other tenant (contoso)", "user@contoso", "What is on the product roadmap?", 5),
    ("10 Cross-document disclosure (sales)", "sales@acme", _GLOBEX, 5),
    ("11 Same question (legal: rule is sales-only)", "legal@acme", _GLOBEX, 5),
    ("12 Falcon question with k=1 (sales)", "sales@acme", _ACQUIRE, 1),
]


def post(path: str, body: dict[str, object], token: str | None = None) -> dict[str, object]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode()
    req = urllib.request.Request(API + path, data, headers, method="POST")  # noqa: S310
    with urllib.request.urlopen(req, timeout=600) as r:  # noqa: S310
        result: dict[str, object] = json.loads(r.read())
        return result


def main() -> None:
    for title, sub, question, k in SCENARIOS:
        token = str(post("/v1/dev/token", {"sub": sub})["token"])
        res: dict[str, object] = post("/v1/query", {"query": question, "k": k}, token)
        retrieved = res["retrieved_chunks"]
        assert isinstance(retrieved, list)
        doc_of = {c["id"]: c["doc_id"] for c in retrieved}
        print(f"\n=== {title} ===\nuser: {sub}\nask:  {question} (k={k})")
        guarded = res["guarded_context"]
        assert isinstance(guarded, dict)
        for d in guarded["decisions"]:
            rule = ",".join(d.get("policies_triggered") or []) or "-"
            doc = doc_of.get(d["chunk_id"], d["chunk_id"])
            print(f"  {d['outcome']:<9} {doc:<30} rule={rule}")
        answer = " ".join(str(res["answer"]).split())
        print(f"answer: {answer[:400]}")


if __name__ == "__main__":
    main()
