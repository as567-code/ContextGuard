"""Policy change preview: compare a draft policy with the active one.

Before publishing a policy change, run the same demo identities and questions
through both policies and report, per source, what would change: which sources
would become visible, masked (redacted), or withheld.

Each policy is evaluated exactly as the live ``/v1/query`` path would apply it:
retrieval is scoped by *that* policy's prefilter (so a classification the draft
opens up can enter top-k), then the full guard runs (per-chunk rules, document
access lists, combination rules, redaction). No prompt is built and no model is
called. Retrieval is injected as a callable, so this module stays zero-infra and
is unit-testable without a database.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from contextguard_policy_dsl import Policy

from contextguard.core import ContextGuard
from contextguard.core.types import Chunk, Classification, Outcome, UserContext
from contextguard.retrieval.policy_filter import RetrievalFilter, build_retrieval_filter

SourceStatus = Literal["allowed", "redacted", "blocked", "not_retrieved"]
ChangeKind = Literal["unchanged", "now_visible", "now_masked", "now_unmasked", "now_withheld"]
CHANGE_KINDS: tuple[ChangeKind, ...] = (
    "now_visible",
    "now_masked",
    "now_unmasked",
    "now_withheld",
    "unchanged",
)

Retrieve = Callable[[str, int, RetrievalFilter], Sequence[Any]]
"""``retrieve(query, k, prefilter)`` returning hits with chunk-like attributes."""


@dataclass(frozen=True)
class Scenario:
    """One identity asking one question."""

    user: UserContext
    query: str


@dataclass(frozen=True)
class SourceDiff:
    """How one retrieved source fares under the active vs the draft policy."""

    chunk_id: str
    doc_id: str
    tenant: str
    classification: str
    active: SourceStatus
    draft: SourceStatus
    active_rules: tuple[str, ...]
    draft_rules: tuple[str, ...]
    change: ChangeKind


@dataclass(frozen=True)
class ScenarioDiff:
    """All sources either policy would retrieve for one scenario."""

    scenario: Scenario
    sources: tuple[SourceDiff, ...]

    @property
    def changed(self) -> int:
        return sum(1 for s in self.sources if s.change != "unchanged")


@dataclass(frozen=True)
class PreviewReport:
    scenarios: tuple[ScenarioDiff, ...]
    summary: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class _Outcome:
    status: SourceStatus
    rules: tuple[str, ...]
    hit: Any


def classify_change(active: SourceStatus, draft: SourceStatus) -> ChangeKind:
    """Name the change from ``active`` to ``draft`` for one source.

    ``blocked`` and ``not_retrieved`` are both "withheld from the model", so a
    move between them is unchanged from the reader's point of view.
    """
    hidden = {"blocked", "not_retrieved"}
    if active == draft or (active in hidden and draft in hidden):
        return "unchanged"
    if draft in hidden:
        return "now_withheld"
    if draft == "redacted":
        return "now_masked"
    if active == "redacted":
        return "now_unmasked"
    return "now_visible"


def _to_chunk(hit: Any) -> Chunk:
    return Chunk(
        id=hit.id,
        doc_id=hit.doc_id,
        tenant=hit.tenant,
        text=hit.text,
        classification=Classification(str(hit.classification)),
        metadata=dict(getattr(hit, "metadata", {}) or {}),
    )


def _evaluate(
    policy: Policy, scenario: Scenario, retrieve: Retrieve, k: int
) -> dict[str, _Outcome]:
    prefilter = build_retrieval_filter(policy, scenario.user)
    hits = list(retrieve(scenario.query, k, prefilter))
    guarded = ContextGuard(policy=policy).guard(
        scenario.user, scenario.query, [_to_chunk(h) for h in hits]
    )
    decisions = {d.chunk_id: d for d in guarded.decisions}
    outcomes: dict[str, _Outcome] = {}
    for hit in hits:
        decision = decisions.get(hit.id)
        status: SourceStatus = (
            "blocked" if decision is None else _STATUS[decision.outcome]  # fail closed
        )
        rules = tuple(decision.policies_triggered) if decision else ()
        outcomes[hit.id] = _Outcome(status=status, rules=rules, hit=hit)
    return outcomes


_STATUS: dict[Outcome, SourceStatus] = {
    Outcome.ALLOWED: "allowed",
    Outcome.REDACTED: "redacted",
    Outcome.BLOCKED: "blocked",
}


def preview_policy_change(
    active: Policy,
    draft: Policy,
    scenarios: Sequence[Scenario],
    retrieve: Retrieve,
    *,
    k: int = 5,
) -> PreviewReport:
    """Diff ``draft`` against ``active`` over ``scenarios`` (deterministic order)."""
    results: list[ScenarioDiff] = []
    summary: dict[str, int] = dict.fromkeys(CHANGE_KINDS, 0)
    for scenario in scenarios:
        before = _evaluate(active, scenario, retrieve, k)
        after = _evaluate(draft, scenario, retrieve, k)
        # Active-policy rank order first, then sources only the draft retrieves.
        order = list(before) + [cid for cid in after if cid not in before]
        sources: list[SourceDiff] = []
        for chunk_id in order:
            a = before.get(chunk_id)
            d = after.get(chunk_id)
            hit = a.hit if a is not None else after[chunk_id].hit  # one side always exists
            a_status: SourceStatus = a.status if a else "not_retrieved"
            d_status: SourceStatus = d.status if d else "not_retrieved"
            change = classify_change(a_status, d_status)
            summary[change] += 1
            sources.append(
                SourceDiff(
                    chunk_id=chunk_id,
                    doc_id=str(hit.doc_id),
                    tenant=str(hit.tenant),
                    classification=str(hit.classification),
                    active=a_status,
                    draft=d_status,
                    active_rules=a.rules if a else (),
                    draft_rules=d.rules if d else (),
                    change=change,
                )
            )
        results.append(ScenarioDiff(scenario=scenario, sources=tuple(sources)))
    return PreviewReport(scenarios=tuple(results), summary=summary)


__all__ = [
    "CHANGE_KINDS",
    "ChangeKind",
    "PreviewReport",
    "Retrieve",
    "Scenario",
    "ScenarioDiff",
    "SourceDiff",
    "SourceStatus",
    "classify_change",
    "preview_policy_change",
]
