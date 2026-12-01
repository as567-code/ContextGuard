"""Document-level access stage: per-document user/group access lists.

Runs after the per-chunk policy. Any chunk the policy did not already block is
checked against its document's access list (``access_groups`` / ``access_users``
in chunk metadata). A caller who is neither listed nor in a listed group gets the
chunk blocked with the ``document-acl`` rule, so the decision is auditable in the
evidence record exactly like a policy rule.

This is defense in depth: the live query path already pushes the same check into
retrieval (SQL ``WHERE`` + BM25 filter) so restricted chunks never enter top-k.
The guard re-checks because ``/v1/guard`` callers supply their own chunks.
"""

from __future__ import annotations

from contextguard.core.access import can_access
from contextguard.core.pipeline import PipelineContext
from contextguard.core.types import ChunkDecision, Outcome

DOCUMENT_ACL_RULE = "document-acl"


class DocumentAccessStage:
    """Block chunks whose document access list excludes the caller."""

    name = "document_access"

    def run(self, ctx: PipelineContext) -> PipelineContext:
        for chunk in ctx.candidate_chunks:
            current = ctx.decisions.get(chunk.id)
            if current is not None and current.outcome is Outcome.BLOCKED:
                continue
            if can_access(chunk.metadata, ctx.user.sub, ctx.user.groups):
                continue
            ctx.mark_decided(
                ChunkDecision(
                    chunk_id=chunk.id,
                    outcome=Outcome.BLOCKED,
                    reasons=[f"rule:{DOCUMENT_ACL_RULE}", "acl:caller-not-in-access-list"],
                    policies_triggered=[DOCUMENT_ACL_RULE],
                )
            )
        return ctx


__all__ = ["DOCUMENT_ACL_RULE", "DocumentAccessStage"]
