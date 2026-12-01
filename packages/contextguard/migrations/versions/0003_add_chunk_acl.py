"""add document-level access lists to chunks.

Revision ID: 0003_add_chunk_acl
Revises: 0002_create_evidence
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "0003_add_chunk_acl"
down_revision: str | None = "0002_create_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for column in ("acl_groups", "acl_users"):
        op.add_column(
            "chunks",
            sa.Column(column, ARRAY(sa.String()), nullable=False, server_default="{}"),
        )
    # GIN index serves the `acl_groups && :groups` overlap predicate in the kNN WHERE.
    op.create_index("ix_chunks_acl_groups", "chunks", ["acl_groups"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_chunks_acl_groups", table_name="chunks")
    op.drop_column("chunks", "acl_users")
    op.drop_column("chunks", "acl_groups")
