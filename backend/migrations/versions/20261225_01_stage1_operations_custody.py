"""stage1_operations_custody

Revision ID: 20261225_01
Revises: 71e6e350a56f
Create Date: 2026-12-25 10:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20261225_01"
down_revision: str | None = "71e6e350a56f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "transporters",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("mode_capabilities", sa.JSON(), nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("contact_phone", sa.String(length=50), nullable=True),
        sa.Column("rating_score", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_org_transporter_code"),
    )
    op.create_index("ix_transporters_org_active", "transporters", ["organization_id", "is_active"])
    op.create_index(op.f("ix_transporters_organization_id"), "transporters", ["organization_id"])

    with op.batch_alter_table("shipments", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("operational_status", sa.String(length=40), nullable=False, server_default="draft")
        )
        batch_op.add_column(sa.Column("customer_name", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("package_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("gross_weight_kg", sa.Numeric(precision=18, scale=4), nullable=True))
        batch_op.add_column(sa.Column("net_weight_kg", sa.Numeric(precision=18, scale=4), nullable=True))
        batch_op.add_column(sa.Column("expected_dispatch_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("expected_delivery_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("actual_delivery_date", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("assigned_operator_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("transporter_id", sa.String(length=36), nullable=True))
        batch_op.add_column(sa.Column("risk_score_cached", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("delay_hours_cached", sa.Float(), nullable=True))
        batch_op.create_index(op.f("ix_shipments_operational_status"), ["operational_status"])
        batch_op.create_index(op.f("ix_shipments_assigned_operator_id"), ["assigned_operator_id"])
        batch_op.create_index(op.f("ix_shipments_transporter_id"), ["transporter_id"])
        batch_op.create_foreign_key(
            "fk_shipments_assigned_operator_id", "users", ["assigned_operator_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_shipments_transporter_id", "transporters", ["transporter_id"], ["id"], ondelete="SET NULL"
        )

    op.create_table(
        "shipment_events",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("operational_status", sa.String(length=40), nullable=True),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("location_name", sa.String(length=200), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("actor_user_id", sa.String(length=36), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("evidence_hash", sa.String(length=64), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_org_event_idempotency"),
    )
    op.create_index(op.f("ix_shipment_events_event_type"), "shipment_events", ["event_type"])
    op.create_index("ix_shipment_events_org_time", "shipment_events", ["organization_id", "occurred_at"])
    op.create_index(op.f("ix_shipment_events_organization_id"), "shipment_events", ["organization_id"])
    op.create_index("ix_shipment_events_ship_time", "shipment_events", ["shipment_id", "occurred_at"])
    op.create_index(op.f("ix_shipment_events_shipment_id"), "shipment_events", ["shipment_id"])

    op.create_table(
        "custody_handovers",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("sender_name", sa.String(length=200), nullable=False),
        sa.Column("sender_role", sa.String(length=80), nullable=False),
        sa.Column("receiver_name", sa.String(length=200), nullable=False),
        sa.Column("receiver_role", sa.String(length=80), nullable=False),
        sa.Column("location_name", sa.String(length=200), nullable=False),
        sa.Column("handed_over_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("condition_status", sa.String(length=40), nullable=False),
        sa.Column("quantity_expected", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("quantity_received", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("unit", sa.String(length=40), nullable=True),
        sa.Column("acknowledgment_type", sa.String(length=40), nullable=False),
        sa.Column("acknowledged_by", sa.String(length=200), nullable=True),
        sa.Column("discrepancy_flag", sa.Boolean(), nullable=False),
        sa.Column("discrepancy_notes", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("created_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_custody_org_status", "custody_handovers", ["organization_id", "verification_status"])
    op.create_index(op.f("ix_custody_handovers_organization_id"), "custody_handovers", ["organization_id"])
    op.create_index(op.f("ix_custody_handovers_shipment_id"), "custody_handovers", ["shipment_id"])
    op.create_index("ix_custody_ship_seq", "custody_handovers", ["shipment_id", "sequence_no"])

    op.create_table(
        "handover_evidence",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("handover_id", sa.String(length=36), nullable=False),
        sa.Column("document_id", sa.String(length=36), nullable=True),
        sa.Column("document_version_id", sa.String(length=36), nullable=True),
        sa.Column("evidence_type", sa.String(length=40), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column("sha256_hash", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_version_id"], ["document_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["handover_id"], ["custody_handovers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_handover_evidence_handover_id"), "handover_evidence", ["handover_id"])
    op.create_index(op.f("ix_handover_evidence_organization_id"), "handover_evidence", ["organization_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_handover_evidence_organization_id"), table_name="handover_evidence")
    op.drop_index(op.f("ix_handover_evidence_handover_id"), table_name="handover_evidence")
    op.drop_table("handover_evidence")

    op.drop_index("ix_custody_ship_seq", table_name="custody_handovers")
    op.drop_index(op.f("ix_custody_handovers_shipment_id"), table_name="custody_handovers")
    op.drop_index(op.f("ix_custody_handovers_organization_id"), table_name="custody_handovers")
    op.drop_index("ix_custody_org_status", table_name="custody_handovers")
    op.drop_table("custody_handovers")

    op.drop_index(op.f("ix_shipment_events_shipment_id"), table_name="shipment_events")
    op.drop_index("ix_shipment_events_ship_time", table_name="shipment_events")
    op.drop_index(op.f("ix_shipment_events_organization_id"), table_name="shipment_events")
    op.drop_index("ix_shipment_events_org_time", table_name="shipment_events")
    op.drop_index(op.f("ix_shipment_events_event_type"), table_name="shipment_events")
    op.drop_table("shipment_events")

    with op.batch_alter_table("shipments", schema=None) as batch_op:
        batch_op.drop_constraint("fk_shipments_transporter_id", type_="foreignkey")
        batch_op.drop_constraint("fk_shipments_assigned_operator_id", type_="foreignkey")
        batch_op.drop_index(op.f("ix_shipments_transporter_id"))
        batch_op.drop_index(op.f("ix_shipments_assigned_operator_id"))
        batch_op.drop_index(op.f("ix_shipments_operational_status"))
        batch_op.drop_column("delay_hours_cached")
        batch_op.drop_column("risk_score_cached")
        batch_op.drop_column("transporter_id")
        batch_op.drop_column("assigned_operator_id")
        batch_op.drop_column("actual_delivery_date")
        batch_op.drop_column("expected_delivery_date")
        batch_op.drop_column("expected_dispatch_date")
        batch_op.drop_column("net_weight_kg")
        batch_op.drop_column("gross_weight_kg")
        batch_op.drop_column("package_count")
        batch_op.drop_column("customer_name")
        batch_op.drop_column("operational_status")

    op.drop_index(op.f("ix_transporters_organization_id"), table_name="transporters")
    op.drop_index("ix_transporters_org_active", table_name="transporters")
    op.drop_table("transporters")

