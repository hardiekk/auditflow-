"""stage5_ecosystem_twin

Revision ID: 20261225_06
Revises: 20261225_05
Create Date: 2026-12-25 16:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_06"
down_revision: str | None = "20261225_05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "partner_connections",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("partner_org_name", sa.String(length=200), nullable=False),
        sa.Column("partner_type", sa.String(length=40), nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=False),
        sa.Column("access_scope", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_partner_connections_organization_id", "partner_connections", ["organization_id"])

    op.create_table(
        "shared_shipment_access",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("partner_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("shared_fields_scope", sa.String(length=80), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("shared_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["partner_id"], ["partner_connections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shared_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "partner_id", "shipment_id", name="uq_org_partner_ship"),
    )
    op.create_index("ix_shared_shipment_access_organization_id", "shared_shipment_access", ["organization_id"])

    op.create_table(
        "freight_listings",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("origin", sa.String(length=160), nullable=False),
        sa.Column("destination", sa.String(length=160), nullable=False),
        sa.Column("transport_mode", sa.String(length=30), nullable=False),
        sa.Column("weight_kg", sa.Float(), nullable=False),
        sa.Column("volume_cbm", sa.Float(), nullable=False),
        sa.Column("target_budget", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_freight_listings_organization_id", "freight_listings", ["organization_id"])

    op.create_table(
        "freight_quotes",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("listing_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_name", sa.String(length=200), nullable=False),
        sa.Column("quoted_amount", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("transit_days", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["listing_id"], ["freight_listings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_freight_quotes_organization_id", "freight_quotes", ["organization_id"])
    op.create_index("ix_freight_quotes_listing_id", "freight_quotes", ["listing_id"])

    op.create_table(
        "marketplace_bookings",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("listing_id", sa.String(length=36), nullable=False),
        sa.Column("quote_id", sa.String(length=36), nullable=False),
        sa.Column("carrier_name", sa.String(length=200), nullable=False),
        sa.Column("agreed_amount", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["listing_id"], ["freight_listings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["quote_id"], ["freight_quotes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_marketplace_bookings_organization_id", "marketplace_bookings", ["organization_id"])

    op.create_table(
        "carbon_emission_records",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("transport_mode", sa.String(length=30), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=False),
        sa.Column("weight_tonnes", sa.Float(), nullable=False),
        sa.Column("emission_factor_kg_per_tkm", sa.Float(), nullable=False),
        sa.Column("emission_factor_source", sa.String(length=200), nullable=False),
        sa.Column("estimated_co2e_kg", sa.Float(), nullable=False),
        sa.Column("lower_emission_alternative_mode", sa.String(length=30), nullable=True),
        sa.Column("alternative_co2e_kg", sa.Float(), nullable=True),
        sa.Column("assumptions_text", sa.Text(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_carbon_emission_records_organization_id", "carbon_emission_records", ["organization_id"])
    op.create_index("ix_carbon_org_ship", "carbon_emission_records", ["organization_id", "shipment_id"])

    op.create_table(
        "return_shipments",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("original_shipment_id", sa.String(length=36), nullable=False),
        sa.Column("rma_number", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.String(length=60), nullable=False),
        sa.Column("condition_grade", sa.String(length=40), nullable=False),
        sa.Column("restocking_outcome", sa.String(length=120), nullable=True),
        sa.Column("refund_amount", sa.Float(), nullable=False),
        sa.Column("reverse_freight_cost", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["original_shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "rma_number", name="uq_org_rma_number"),
    )
    op.create_index("ix_return_shipments_organization_id", "return_shipments", ["organization_id"])

    op.create_table(
        "integration_connectors",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("provider_key", sa.String(length=60), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("endpoint_url", sa.String(length=400), nullable=True),
        sa.Column("auth_type", sa.String(length=40), nullable=False),
        sa.Column("is_configured", sa.Boolean(), nullable=False),
        sa.Column("connection_status", sa.String(length=30), nullable=False),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("webhook_secret_hash", sa.String(length=128), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "provider_key", name="uq_org_integration_key"),
    )
    op.create_index("ix_integration_connectors_organization_id", "integration_connectors", ["organization_id"])

    op.create_table(
        "integration_logs",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("connector_id", sa.String(length=36), nullable=True),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("signature_valid", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("payload_summary", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["connector_id"], ["integration_connectors.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_integration_logs_organization_id", "integration_logs", ["organization_id"])
    op.create_index("ix_int_log_org_conn", "integration_logs", ["organization_id", "connector_id"])


def downgrade() -> None:
    op.drop_index("ix_int_log_org_conn", table_name="integration_logs")
    op.drop_index("ix_integration_logs_organization_id", table_name="integration_logs")
    op.drop_table("integration_logs")

    op.drop_index("ix_integration_connectors_organization_id", table_name="integration_connectors")
    op.drop_table("integration_connectors")

    op.drop_index("ix_return_shipments_organization_id", table_name="return_shipments")
    op.drop_table("return_shipments")

    op.drop_index("ix_carbon_org_ship", table_name="carbon_emission_records")
    op.drop_index("ix_carbon_emission_records_organization_id", table_name="carbon_emission_records")
    op.drop_table("carbon_emission_records")

    op.drop_index("ix_marketplace_bookings_organization_id", table_name="marketplace_bookings")
    op.drop_table("marketplace_bookings")

    op.drop_index("ix_freight_quotes_listing_id", table_name="freight_quotes")
    op.drop_index("ix_freight_quotes_organization_id", table_name="freight_quotes")
    op.drop_table("freight_quotes")

    op.drop_index("ix_freight_listings_organization_id", table_name="freight_listings")
    op.drop_table("freight_listings")

    op.drop_index("ix_shared_shipment_access_organization_id", table_name="shared_shipment_access")
    op.drop_table("shared_shipment_access")

    op.drop_index("ix_partner_connections_organization_id", table_name="partner_connections")
    op.drop_table("partner_connections")

