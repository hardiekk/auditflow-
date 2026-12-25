from datetime import datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDTimestampMixin, utcnow


class OperationalStatus(str, Enum):
    DRAFT = "draft"
    BOOKED = "booked"
    IN_TRANSIT = "in_transit"
    AT_WAREHOUSE = "at_warehouse"
    DELAYED = "delayed"
    DELIVERED = "delivered"
    CLOSED = "closed"
    EXCEPTION = "exception"


class Transporter(Base, UUIDTimestampMixin):
    __tablename__ = "transporters"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_org_transporter_code"),
        Index("ix_transporters_org_active", "organization_id", "is_active"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    mode_capabilities: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rating_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ShipmentEvent(Base, UUIDTimestampMixin):
    __tablename__ = "shipment_events"
    __table_args__ = (
        Index("ix_shipment_events_ship_time", "shipment_id", "occurred_at"),
        Index("ix_shipment_events_org_time", "organization_id", "occurred_at"),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_org_event_idempotency"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    operational_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    actor_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    evidence_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)


class CustodyHandover(Base, UUIDTimestampMixin):
    __tablename__ = "custody_handovers"
    __table_args__ = (
        Index("ix_custody_ship_seq", "shipment_id", "sequence_no"),
        Index("ix_custody_org_status", "organization_id", "verification_status"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sender_name: Mapped[str] = mapped_column(String(200), nullable=False)
    sender_role: Mapped[str] = mapped_column(String(80), nullable=False)
    receiver_name: Mapped[str] = mapped_column(String(200), nullable=False)
    receiver_role: Mapped[str] = mapped_column(String(80), nullable=False)
    location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    handed_over_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    condition_status: Mapped[str] = mapped_column(String(40), default="good", nullable=False)
    quantity_expected: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    quantity_received: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    acknowledgment_type: Mapped[str] = mapped_column(
        String(40), default="pending", nullable=False
    )
    acknowledged_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    discrepancy_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discrepancy_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(40), default="pending_proof", nullable=False
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    evidence_items: Mapped[list["HandoverEvidence"]] = relationship(
        back_populates="handover", cascade="all, delete-orphan"
    )


class HandoverEvidence(Base, UUIDTimestampMixin):
    __tablename__ = "handover_evidence"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    handover_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("custody_handovers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    document_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("document_versions.id", ondelete="SET NULL"), nullable=True
    )
    evidence_type: Mapped[str] = mapped_column(String(40), default="pod", nullable=False)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    handover: Mapped["CustodyHandover"] = relationship(back_populates="evidence_items")

