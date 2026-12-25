"""integrations_readiness

Revision ID: 20261225_07
Revises: 20261225_06
Create Date: 2026-12-25 16:35:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_07"
down_revision: str | None = "20261225_06"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "integration_connectors",
        sa.Column("sandbox_mode", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.add_column(
        "integration_connectors",
        sa.Column("credential_hint", sa.String(length=40), nullable=True),
    )
    op.add_column(
        "integration_connectors",
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "integration_connectors",
        sa.Column("latency_ms", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("integration_connectors", "latency_ms")
    op.drop_column("integration_connectors", "last_sync_at")
    op.drop_column("integration_connectors", "credential_hint")
    op.drop_column("integration_connectors", "sandbox_mode")

