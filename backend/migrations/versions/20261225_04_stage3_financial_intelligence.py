"""stage3_financial_intelligence

Revision ID: 20261225_04
Revises: 20261225_03
Create Date: 2026-12-25 15:45:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_04"
down_revision: str | None = "20261225_03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "freight_rate_cards",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("origin_region", sa.String(length=120), nullable=True),
        sa.Column("destination_region", sa.String(length=120), nullable=True),
        sa.Column("transport_mode", sa.String(length=30), nullable=False),
        sa.Column("vehicle_type", sa.String(length=60), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("base_rate", sa.Float(), nullable=False),
        sa.Column("rate_per_km", sa.Float(), nullable=False),
        sa.Column("rate_per_kg", sa.Float(), nullable=False),
        sa.Column("rate_per_cbm", sa.Float(), nullable=False),
        sa.Column("fuel_surcharge_pct", sa.Float(), nullable=False),
        sa.Column("toll_allowance", sa.Float(), nullable=False),
        sa.Column("waiting_charge_per_hour", sa.Float(), nullable=False),
        sa.Column("loading_unloading_charge", sa.Float(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("approval_status", sa.String(length=30), nullable=False),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", "version_no", name="uq_org_rate_code_ver"),
    )
    op.create_index("ix_freight_rate_cards_organization_id", "freight_rate_cards", ["organization_id"])
    op.create_index("ix_rate_cards_org_active", "freight_rate_cards", ["organization_id", "is_active"])

    op.create_table(
        "freight_invoices",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("rate_card_id", sa.String(length=36), nullable=True),
        sa.Column("document_id", sa.String(length=36), nullable=True),
        sa.Column("invoice_number", sa.String(length=120), nullable=False),
        sa.Column("invoice_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("base_freight_amount", sa.Float(), nullable=False),
        sa.Column("fuel_surcharge_amount", sa.Float(), nullable=False),
        sa.Column("toll_amount", sa.Float(), nullable=False),
        sa.Column("waiting_charge_amount", sa.Float(), nullable=False),
        sa.Column("loading_charge_amount", sa.Float(), nullable=False),
        sa.Column("other_charges_amount", sa.Float(), nullable=False),
        sa.Column("tax_amount", sa.Float(), nullable=False),
        sa.Column("total_billed_amount", sa.Float(), nullable=False),
        sa.Column("expected_amount", sa.Float(), nullable=False),
        sa.Column("variance_amount", sa.Float(), nullable=False),
        sa.Column("audit_status", sa.String(length=30), nullable=False),
        sa.Column("duplicate_of_invoice_id", sa.String(length=36), nullable=True),
        sa.Column("findings_json", sa.JSON(), nullable=True),
        sa.Column("line_items_json", sa.JSON(), nullable=True),
        sa.Column("dispute_reason", sa.Text(), nullable=True),
        sa.Column("resolved_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["rate_card_id"], ["freight_rate_cards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_freight_invoices_organization_id", "freight_invoices", ["organization_id"])
    op.create_index("ix_freight_invoices_shipment_id", "freight_invoices", ["shipment_id"])
    op.create_index("ix_freight_inv_org_ship", "freight_invoices", ["organization_id", "shipment_id"])
    op.create_index("ix_freight_inv_org_num", "freight_invoices", ["organization_id", "invoice_number"])

    op.create_table(
        "expense_transactions",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("expected_amount", sa.Float(), nullable=False),
        sa.Column("actual_amount", sa.Float(), nullable=False),
        sa.Column("variance_amount", sa.Float(), nullable=False),
        sa.Column("leakage_flag", sa.Boolean(), nullable=False),
        sa.Column("leakage_reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("evidence_note", sa.Text(), nullable=True),
        sa.Column("recorded_by_id", sa.String(length=36), nullable=True),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expense_transactions_organization_id", "expense_transactions", ["organization_id"])
    op.create_index("ix_expense_transactions_shipment_id", "expense_transactions", ["shipment_id"])
    op.create_index("ix_expense_org_ship", "expense_transactions", ["organization_id", "shipment_id"])

    op.create_table(
        "shipment_financial_closures",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("customer_invoice_number", sa.String(length=120), nullable=True),
        sa.Column("customer_billed_amount", sa.Float(), nullable=False),
        sa.Column("customer_paid_amount", sa.Float(), nullable=False),
        sa.Column("transporter_payable_amount", sa.Float(), nullable=False),
        sa.Column("transporter_paid_amount", sa.Float(), nullable=False),
        sa.Column("total_expenses_amount", sa.Float(), nullable=False),
        sa.Column("net_margin_amount", sa.Float(), nullable=False),
        sa.Column("delivery_confirmed", sa.Boolean(), nullable=False),
        sa.Column("pod_received", sa.Boolean(), nullable=False),
        sa.Column("freight_reconciled", sa.Boolean(), nullable=False),
        sa.Column("customer_invoiced", sa.Boolean(), nullable=False),
        sa.Column("payment_settled", sa.Boolean(), nullable=False),
        sa.Column("closure_status", sa.String(length=30), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_by_id", sa.String(length=36), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["closed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "shipment_id", name="uq_org_ship_closure"),
    )
    op.create_index("ix_shipment_financial_closures_organization_id", "shipment_financial_closures", ["organization_id"])
    op.create_index("ix_shipment_financial_closures_shipment_id", "shipment_financial_closures", ["shipment_id"])


def downgrade() -> None:
    op.drop_index("ix_shipment_financial_closures_shipment_id", table_name="shipment_financial_closures")
    op.drop_index("ix_shipment_financial_closures_organization_id", table_name="shipment_financial_closures")
    op.drop_table("shipment_financial_closures")

    op.drop_index("ix_expense_org_ship", table_name="expense_transactions")
    op.drop_index("ix_expense_transactions_shipment_id", table_name="expense_transactions")
    op.drop_index("ix_expense_transactions_organization_id", table_name="expense_transactions")
    op.drop_table("expense_transactions")

    op.drop_index("ix_freight_inv_org_num", table_name="freight_invoices")
    op.drop_index("ix_freight_inv_org_ship", table_name="freight_invoices")
    op.drop_index("ix_freight_invoices_shipment_id", table_name="freight_invoices")
    op.drop_index("ix_freight_invoices_organization_id", table_name="freight_invoices")
    op.drop_table("freight_invoices")

    op.drop_index("ix_rate_cards_org_active", table_name="freight_rate_cards")
    op.drop_index("ix_freight_rate_cards_organization_id", table_name="freight_rate_cards")
    op.drop_table("freight_rate_cards")

