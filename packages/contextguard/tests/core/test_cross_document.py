"""Core tier: cross-document disclosure prevention (mosaic-effect protection).

A combination rule judges the *set* of sources about to reach the model. Each
source must pass on its own, the pair must trigger the rule, and sources about
different projects must still be usable together. Zero-infra: pure guard calls.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from contextguard.core import ContextGuard
from contextguard.core.types import Chunk, Classification, Outcome, UserContext
from contextguard_policy_dsl import CombinationCandidate, Policy, PolicyEngine
from pydantic import ValidationError

_REPO_ROOT = Path(__file__).resolve().parents[4]

POLICY = Policy.from_dict(
    {
        "version": 1,
        "default_effect": "allow",
        "roles": {"manager": {"inherits": ["sales"]}},
        "rules": [
            {
                "id": "tenant-isolation",
                "effect": "deny",
                "priority": 100,
                "when": [{"field": "chunk.tenant", "op": "neq", "ref": "user.tenant"}],
            }
        ],
        "combinations": [
            {
                "id": "no-partner-launch-date",
                "group_by": "project",
                "all_of": ["partner-identity", "launch-date"],
                "when": [{"field": "user.roles", "op": "contains", "value": "sales"}],
            }
        ],
    }
)

SALES = UserContext(sub="sales@acme", tenant="acme", role="sales", purpose="support")
MANAGER = UserContext(sub="mgr@acme", tenant="acme", role="manager", purpose="support")
LEGAL = UserContext(sub="legal@acme", tenant="acme", role="legal", purpose="audit")


def _chunk(cid: str, *, project: str, tags: str, text: str = "") -> Chunk:
    return Chunk(
        id=cid,
        doc_id=f"doc-{cid}",
        tenant="acme",
        classification=Classification.INTERNAL,
        text=text or f"source {cid}",
        metadata={"project": project, "tags": tags},
    )


CALENDAR = _chunk(
    "calendar", project="kestrel", tags="launch-date", text="Kestrel goes live July 8."
)
PARTNER = _chunk("partner", project="kestrel", tags="partner-identity", text="Kestrel is Globex.")
OSPREY = _chunk("osprey", project="osprey", tags="launch-date", text="Osprey goes live Oct 14.")
FILLER = _chunk("filler", project="kestrel", tags="", text="Kestrel status: on track.")


def _outcomes(user: UserContext, chunks: list[Chunk]) -> dict[str, Outcome]:
    result = ContextGuard(policy=POLICY).guard(user, "When does the Globex project launch?", chunks)
    return {d.chunk_id: d.outcome for d in result.decisions}


@pytest.mark.parametrize("source", [CALENDAR, PARTNER])
def test_each_source_passes_alone(source: Chunk) -> None:
    assert _outcomes(SALES, [source]) == {source.id: Outcome.ALLOWED}


def test_the_pair_triggers_the_rule_and_withholds_one_source() -> None:
    guard = ContextGuard(policy=POLICY)
    result = guard.guard(SALES, "When does the Globex project launch?", [PARTNER, CALENDAR])
    decisions = {d.chunk_id: d for d in result.decisions}

    # Higher-ranked source is kept; the one completing the combination is withheld.
    assert decisions["partner"].outcome is Outcome.ALLOWED
    withheld = decisions["calendar"]
    assert withheld.outcome is Outcome.BLOCKED
    assert withheld.policies_triggered == ["no-partner-launch-date"]
    assert "combination:no-partner-launch-date" in withheld.reasons
    assert "combines-with:partner" in withheld.reasons
    assert [c.id for c in result.allowed_chunks] == ["partner"]
    # The model never sees both facts together.
    model_text = " ".join(c.text for c in result.allowed_chunks)
    assert "July 8" not in model_text

    evidence = guard.last_evidence()
    assert evidence is not None
    assert "no-partner-launch-date" in evidence["policies_triggered"]  # type: ignore[operator]


def test_rank_order_decides_which_source_is_withheld() -> None:
    assert _outcomes(SALES, [CALENDAR, PARTNER]) == {
        "calendar": Outcome.ALLOWED,
        "partner": Outcome.BLOCKED,
    }


def test_sources_about_different_projects_combine_freely() -> None:
    assert _outcomes(SALES, [PARTNER, OSPREY]) == {
        "partner": Outcome.ALLOWED,
        "osprey": Outcome.ALLOWED,
    }


def test_untagged_sources_in_the_same_project_are_untouched() -> None:
    outcomes = _outcomes(SALES, [PARTNER, FILLER, CALENDAR])
    assert outcomes == {
        "partner": Outcome.ALLOWED,
        "filler": Outcome.ALLOWED,
        "calendar": Outcome.BLOCKED,
    }


def test_rule_only_applies_to_matching_users() -> None:
    # The rule is scoped to sales; legal may receive the pair.
    assert _outcomes(LEGAL, [PARTNER, CALENDAR]) == {
        "partner": Outcome.ALLOWED,
        "calendar": Outcome.ALLOWED,
    }
    # Role inheritance applies: manager inherits sales.
    assert _outcomes(MANAGER, [PARTNER, CALENDAR])["calendar"] is Outcome.BLOCKED


def test_blocked_sources_do_not_count_toward_a_combination() -> None:
    other_tenant = PARTNER.model_copy(update={"id": "partner-x", "tenant": "contoso"})
    # The partner source is blocked by tenant isolation, so the calendar is safe.
    assert _outcomes(SALES, [other_tenant, CALENDAR]) == {
        "partner-x": Outcome.BLOCKED,
        "calendar": Outcome.ALLOWED,
    }


def test_engine_is_deterministic_and_pure() -> None:
    engine = PolicyEngine(POLICY)
    user = {"sub": "s", "tenant": "acme", "roles": ["sales"]}
    candidates = [
        CombinationCandidate("a", {"project": "p"}, frozenset({"partner-identity"})),
        CombinationCandidate("b", {"project": "p"}, frozenset({"launch-date"})),
        CombinationCandidate("c", {"project": "q"}, frozenset({"launch-date"})),
    ]
    first = engine.combination_withholds(user, candidates)
    assert first == engine.combination_withholds(user, candidates)
    assert [(h.withheld_id, h.partners, h.group) for h in first] == [("b", ("a",), "p")]


@pytest.mark.parametrize(
    "bad",
    [
        {"id": "x", "all_of": ["only-one"]},
        {"id": "x", "all_of": ["a", "a"]},
        {"id": "x", "all_of": ["a", "b"], "group_by": " "},
        {
            "id": "x",
            "all_of": ["a", "b"],
            "when": [{"field": "chunk.tenant", "op": "eq", "value": "acme"}],
        },
    ],
)
def test_invalid_combination_rules_are_rejected(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Policy.from_dict({"combinations": [bad]})


def test_combination_ids_must_not_clash_with_rule_ids() -> None:
    with pytest.raises(ValidationError):
        Policy.from_dict(
            {
                "rules": [{"id": "dup", "effect": "deny"}],
                "combinations": [{"id": "dup", "all_of": ["a", "b"]}],
            }
        )


def test_example_policy_ships_the_demo_combination_rule() -> None:
    guard = ContextGuard.from_policy(_REPO_ROOT / "data" / "policies" / "example.yaml")
    assert guard.policy is not None
    assert [c.id for c in guard.policy.combinations] == ["no-partner-launch-date"]
