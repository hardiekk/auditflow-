from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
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
from app.models.base import UUIDTimestampMixin


class FreightRateCard(Base, UUIDTimestampMixin):
    __tablename__ = "freight_rate_cards"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", "version_no", name="uq_org_rate_code_ver"),
        Index("ix_rate_cards_org_active", "organization_id", "is_active"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    origin_region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    destination_region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    transport_mode: Mapped[str] = mapped_column(String(30), default="road", nullable=False)
    vehicle_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    base_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rate_per_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rate_per_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rate_per_cbm: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fuel_surcharge_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    toll_allowance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    waiting_charge_per_hour: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    loading_unloading_charge: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FreightInvoice(Base, UUIDTimestampMixin):
    __tablename__ = "freight_invoices"
    __table_args__ = (
        Index("ix_freight_inv_org_ship", "organization_id", "shipment_id"),
        Index("ix_freight_inv_org_num", "organization_id", "invoice_number"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True
    )
    rate_card_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("freight_rate_cards.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    invoice_number: Mapped[str] = mapped_column(String(120), nullable=False)
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    base_freight_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fuel_surcharge_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    toll_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    waiting_charge_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    loading_charge_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    other_charges_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tax_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_billed_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    expected_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    variance_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    audit_status: Mapped[str] = mapped_column(String(30), default="pending_audit", nullable=False)
    duplicate_of_invoice_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    findings_json: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    line_items_json: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    dispute_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ExpenseTransaction(Base, UUIDTimestampMixin):
    __tablename__ = "expense_transactions"
    __table_args__ = (Index("ix_expense_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    expected_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    actual_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    variance_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    leakage_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    leakage_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="recorded", nullable=False)
    evidence_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class ShipmentFinancialClosure(Base, UUIDTimestampMixin):
    __tablename__ = "shipment_financial_closures"
    __table_args__ = (
        UniqueConstraint("organization_id", "shipment_id", name="uq_org_ship_closure"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    customer_invoice_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_billed_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    customer_paid_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transporter_payable_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transporter_paid_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_expenses_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_margin_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    delivery_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pod_received: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    freight_reconciled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    customer_invoiced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payment_settled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    closure_status: Mapped[str] = mapped_column(String(30), default="open", nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

