"""add indexing_status and indexing_error to files

Revision ID: c4d5e6f7a8b9
Revises: a1b2c3d4e5f6
Create Date: 2026-12-18 00:00:00.000000

Nullable, no server default, no backfill. Rows that predate this column
stay null so clients keep the legacy lag copy.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "files",
        sa.Column(
            "indexing_status",
            sa.String(length=32),
            nullable=True,
            comment="pending|extracting|embedding|ready|failed; null means legacy row",
        ),
    )
    op.add_column(
        "files",
        sa.Column(
            "indexing_error",
            sa.String(length=64),
            nullable=True,
            comment="Short reason code when indexing_status is failed",
        ),
    )


def downgrade() -> None:
    op.drop_column("files", "indexing_error")
    op.drop_column("files", "indexing_status")
