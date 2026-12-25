from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import UUIDTimestampMixin, utcnow


class PartnerConnection(Base, UUIDTimestampMixin):
    __tablename__ = "partner_connections"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_org_name: Mapped[str] = mapped_column(String(200), nullable=False)
    partner_type: Mapped[str] = mapped_column(String(40), default="carrier", nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), nullable=False)
    access_scope: Mapped[str] = mapped_column(String(60), default="milestones_only", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)


class SharedShipmentAccess(Base, UUIDTimestampMixin):
    __tablename__ = "shared_shipment_access"
    __table_args__ = (
        UniqueConstraint("organization_id", "partner_id", "shipment_id", name="uq_org_partner_ship"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("partner_connections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shared_fields_scope: Mapped[str] = mapped_column(
        String(80), default="milestones_only", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    shared_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class FreightListing(Base, UUIDTimestampMixin):
    __tablename__ = "freight_listings"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    origin: Mapped[str] = mapped_column(String(160), nullable=False)
    destination: Mapped[str] = mapped_column(String(160), nullable=False)
    transport_mode: Mapped[str] = mapped_column(String(30), default="road", nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    volume_cbm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    target_budget: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False)


class FreightQuote(Base, UUIDTimestampMixin):
    __tablename__ = "freight_quotes"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("freight_listings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quoted_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    transit_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="submitted", nullable=False)


class MarketplaceBooking(Base, UUIDTimestampMixin):
    __tablename__ = "marketplace_bookings"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    listing_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("freight_listings.id", ondelete="CASCADE"), nullable=False
    )
    quote_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("freight_quotes.id", ondelete="CASCADE"), nullable=False
    )
    carrier_name: Mapped[str] = mapped_column(String(200), nullable=False)
    agreed_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="confirmed", nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class CarbonEmissionRecord(Base, UUIDTimestampMixin):
    __tablename__ = "carbon_emission_records"
    __table_args__ = (Index("ix_carbon_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transport_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    weight_tonnes: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    emission_factor_kg_per_tkm: Mapped[float] = mapped_column(Float, nullable=False)
    emission_factor_source: Mapped[str] = mapped_column(
        String(200), default="GLEC Framework v3.0 / DEFRA 2024 default factors", nullable=False
    )
    estimated_co2e_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    lower_emission_alternative_mode: Mapped[str | None] = mapped_column(String(30), nullable=True)
    alternative_co2e_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    assumptions_text: Mapped[str] = mapped_column(Text, nullable=False)


class ReturnShipment(Base, UUIDTimestampMixin):
    __tablename__ = "return_shipments"
    __table_args__ = (
        UniqueConstraint("organization_id", "rma_number", name="uq_org_rma_number"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rma_number: Mapped[str] = mapped_column(String(80), nullable=False)
    reason: Mapped[str] = mapped_column(String(60), default="damaged_cargo", nullable=False)
    condition_grade: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    restocking_outcome: Mapped[str | None] = mapped_column(String(120), nullable=True)
    refund_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reverse_freight_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="authorized", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class IntegrationConnector(Base, UUIDTimestampMixin):
    __tablename__ = "integration_connectors"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider_key", name="uq_org_integration_key"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider_key: Mapped[str] = mapped_column(String(60), nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    endpoint_url: Mapped[str | None] = mapped_column(String(400), nullable=True)
    auth_type: Mapped[str] = mapped_column(String(40), default="api_key", nullable=False)
    is_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sandbox_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    credential_hint: Mapped[str | None] = mapped_column(String(40), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(30), default="MISSING_CREDENTIALS", nullable=False)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    webhook_secret_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)


class IntegrationLog(Base, UUIDTimestampMixin):
    __tablename__ = "integration_logs"
    __table_args__ = (
        Index("ix_int_log_org_conn", "organization_id", "connector_id"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connector_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("integration_connectors.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="processed", nullable=False)
    payload_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

