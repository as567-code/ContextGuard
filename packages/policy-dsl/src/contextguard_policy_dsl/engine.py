"""The policy evaluator — pure, deterministic, zero I/O (ADR-003, ADR-005).

``PolicyEngine.evaluate(context)`` resolves a single ``allow``/``deny``/
``redact`` decision for one chunk against one user. The context is a plain
mapping (``{"user": {...}, "chunk": {...}}``) so the engine stays decoupled from
the domain models — the same reason the interface is OPA-swappable.

Determinism is a hard requirement: identical inputs always yield identical
decisions (property-tested). There is no randomness, no clock, no network.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from contextguard_policy_dsl.schema import (
    CLASSIFICATION_ORDER,
    Condition,
    Effect,
    Operator,
    Policy,
)

_MISSING = object()


@dataclass(frozen=True)
class PolicyDecision:
    """The verdict for one (user, chunk) pair."""

    effect: Effect
    matched_rule_id: str | None
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CombinationCandidate:
    """One source about to reach the model, as a combination rule sees it.

    ``attributes`` are the chunk's plain string attributes (``group_by`` is looked
    up here); ``tags`` are the disclosure tags the source carries.
    """

    id: str
    attributes: Mapping[str, str]
    tags: frozenset[str]


@dataclass(frozen=True)
class CombinationHit:
    """A source withheld because, with ``partners``, it would complete ``rule_id``."""

    rule_id: str
    withheld_id: str
    group: str
    partners: tuple[str, ...]


def _resolve(context: Mapping[str, Any], path: str) -> Any:
    """Walk a dotted path (e.g. ``chunk.metadata.owner``) through nested maps."""
    current: Any = context
    for part in path.split("."):
        if isinstance(current, Mapping) and part in current:
            current = current[part]
        else:
            return _MISSING
    return current


def _rank(value: Any) -> int:
    if not isinstance(value, str) or value not in CLASSIFICATION_ORDER:
        raise ValueError(f"value {value!r} is not an ordered classification")
    return CLASSIFICATION_ORDER[value]


def _orderable(value: Any) -> float | int:
    """Map a value to a comparable number: numbers as-is, classification by rank."""
    if isinstance(value, bool):
        raise ValueError("booleans are not orderable")
    if isinstance(value, (int, float)):
        return value
    return _rank(value)


def _match(condition: Condition, context: Mapping[str, Any]) -> bool:
    left = _resolve(context, condition.field)
    if left is _MISSING:
        return False

    if condition.ref is not None:
        right = _resolve(context, condition.ref)
        if right is _MISSING:
            return False
    else:
        right = condition.value

    op = condition.op
    if op is Operator.EQ:
        return bool(left == right)
    if op is Operator.NEQ:
        return bool(left != right)
    if op is Operator.IN:
        return left in right
    if op is Operator.NOT_IN:
        return left not in right
    if op is Operator.CONTAINS:
        return isinstance(left, (list, tuple, set, str)) and right in left
    if op in {Operator.GT, Operator.GTE, Operator.LT, Operator.LTE}:
        try:
            lo, hi = _orderable(left), _orderable(right)
        except ValueError:
            return False
        if op is Operator.GT:
            return lo > hi
        if op is Operator.GTE:
            return lo >= hi
        if op is Operator.LT:
            return lo < hi
        return lo <= hi
    raise ValueError(f"unhandled operator: {op}")  # pragma: no cover


class PolicyEngine:
    """Evaluates a :class:`Policy` against a context mapping."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        # Stable, deterministic order: higher priority first, then declaration order.
        self._rules = sorted(enumerate(policy.rules), key=lambda pair: (-pair[1].priority, pair[0]))

    def evaluate(self, context: Mapping[str, Any]) -> PolicyDecision:
        for _, rule in self._rules:
            if all(_match(c, context) for c in rule.when):
                return PolicyDecision(
                    effect=rule.effect,
                    matched_rule_id=rule.id,
                    reasons=[f"rule:{rule.id}"],
                )
        return PolicyDecision(
            effect=self.policy.default_effect,
            matched_rule_id=None,
            reasons=["default-effect"],
        )

    def allowed_classifications(self, user: Mapping[str, Any]) -> list[str]:
        """Classifications this user is not categorically denied (retrieval prefilter).

        Probes every known classification (:data:`CLASSIFICATION_ORDER`) with a
        best-case chunk - same tenant, no PII, no secrets, zero risk - and keeps
        a classification only when even that best case does not evaluate to
        ``deny``. A real, possibly riskier chunk of a kept classification can only
        be decided more strictly downstream (the authoritative per-chunk pass,
        ADR-005), so the result is sound to push into the SQL ``WHERE`` before
        kNN: it never includes a categorically denied classification.

        ``user`` is the already-prepared user view (roles expanded), exactly as
        :meth:`evaluate` would see it. An empty result means the user is denied
        everything - the candidate set is empty, fail-closed.
        """
        allowed: list[str] = []
        tenant = user.get("tenant") if isinstance(user, Mapping) else None
        for classification in CLASSIFICATION_ORDER:
            probe = {
                "tenant": tenant,
                "classification": classification,
                "pii_count": 0,
                "secret_count": 0,
                "risk_score": 0.0,
            }
            if self.evaluate({"user": user, "chunk": probe}).effect is not Effect.DENY:
                allowed.append(classification)
        return allowed

    def combination_withholds(
        self,
        user: Mapping[str, Any],
        candidates: Sequence[CombinationCandidate],
    ) -> list[CombinationHit]:
        """Return the sources to withhold so no combination rule is completed.

        ``candidates`` are the sources that already passed the per-chunk policy,
        in rank order (best first). For each applicable rule, sources are grouped
        by their ``group_by`` attribute; within a group they are admitted in rank
        order, and a source is withheld when admitting it would make the admitted
        set carry every tag in ``all_of``. Higher-ranked sources are therefore
        kept, the withheld set is minimal for that order, and sources in
        different groups never interact. Deterministic: same input, same output.
        """
        hits: list[CombinationHit] = []
        withheld: set[str] = set()
        context = {"user": user}
        for rule in self.policy.combinations:
            if not all(_match(c, context) for c in rule.when):
                continue
            needed = frozenset(rule.all_of)
            groups: dict[str, list[CombinationCandidate]] = {}
            for candidate in candidates:
                if candidate.id in withheld:
                    continue
                group = candidate.attributes.get(rule.group_by)
                if group:
                    groups.setdefault(group, []).append(candidate)
            for group, members in groups.items():
                covered: set[str] = set()
                admitted: list[CombinationCandidate] = []
                for candidate in members:
                    relevant = candidate.tags & needed
                    if relevant and needed <= covered | relevant:
                        partners = tuple(a.id for a in admitted if a.tags & needed)
                        hits.append(
                            CombinationHit(
                                rule_id=rule.id,
                                withheld_id=candidate.id,
                                group=group,
                                partners=partners,
                            )
                        )
                        withheld.add(candidate.id)
                        continue
                    covered |= relevant
                    admitted.append(candidate)
        return hits


__all__ = ["CombinationCandidate", "CombinationHit", "PolicyDecision", "PolicyEngine"]
