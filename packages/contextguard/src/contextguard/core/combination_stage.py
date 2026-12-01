"""Cross-document disclosure stage (mosaic-effect protection).

Per-chunk rules judge each source alone. This stage judges the *set* that is
about to reach the model: if two or more sources that are each fine on their own
would, together, disclose something a policy ``combinations`` rule protects, the
lowest-ranked source that completes the combination is withheld.

It runs after the per-chunk policy and document access stages and only looks at
chunks still headed for the model (allowed or redacted). A withheld chunk's
decision flips to ``blocked`` with the combination rule id and the partner chunk
ids recorded as reasons, so the evidence viewer shows exactly which pairing fired.
"""

from __future__ import annotations

from contextguard_policy_dsl import CombinationCandidate, PolicyEngine

from contextguard.core.access import TAGS_KEY, split_list
from contextguard.core.pipeline import PipelineContext
from contextguard.core.types import Chunk, ChunkDecision, Outcome

_VISIBLE = (Outcome.ALLOWED, Outcome.REDACTED)


def _candidate(chunk: Chunk) -> CombinationCandidate:
    attributes = {**chunk.metadata, "doc_id": chunk.doc_id, "tenant": chunk.tenant}
    return CombinationCandidate(
        id=chunk.id,
        attributes=attributes,
        tags=frozenset(split_list(chunk.metadata.get(TAGS_KEY))),
    )


class CrossDocumentStage:
    """Withhold sources that would complete a ``combinations`` rule together."""

    name = "cross_document"

    def __init__(self, engine: PolicyEngine) -> None:
        self._engine = engine

    def run(self, ctx: PipelineContext) -> PipelineContext:
        if not self._engine.policy.combinations:
            return ctx
        visible = [
            chunk
            for chunk in ctx.candidate_chunks
            if (decision := ctx.decisions.get(chunk.id)) is None or decision.outcome in _VISIBLE
        ]
        if len(visible) < 2:
            return ctx
        user_view = ctx.user.model_dump(mode="json")
        user_view["roles"] = self._engine.policy.expand_roles(ctx.user.role)
        hits = self._engine.combination_withholds(user_view, [_candidate(c) for c in visible])
        for hit in hits:
            previous = ctx.decisions.get(hit.withheld_id)
            reasons = [
                f"rule:{hit.rule_id}",
                f"combination:{hit.rule_id}",
                f"combination-group:{hit.group}",
            ]
            if hit.partners:
                reasons.append(f"combines-with:{','.join(hit.partners)}")
            ctx.decisions[hit.withheld_id] = ChunkDecision(
                chunk_id=hit.withheld_id,
                outcome=Outcome.BLOCKED,
                reasons=reasons,
                policies_triggered=[
                    *(previous.policies_triggered if previous else []),
                    hit.rule_id,
                ],
            )
        return ctx


__all__ = ["CrossDocumentStage"]
