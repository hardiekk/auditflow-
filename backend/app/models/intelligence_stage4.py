from datetime import datetime

from sqlalchemy import (
    JSON,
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


class RiskAssessment(Base, UUIDTimestampMixin):
    __tablename__ = "risk_assessments"
    __table_args__ = (Index("ix_risk_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    overall_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_band: Mapped[str] = mapped_column(String(20), default="low", nullable=False)
    delay_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discrepancy_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    financial_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cargo_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    certificate_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    transporter_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    factors_json: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        String(300),
        default="Internal operational review-priority indicator only; not a legal determination or proof of fraud.",
        nullable=False,
    )


class WorkflowRule(Base, UUIDTimestampMixin):
    __tablename__ = "workflow_rules"
    __table_args__ = (Index("ix_wf_rules_org_active", "organization_id", "is_active"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(80), nullable=False)
    condition_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class WorkflowExecution(Base, UUIDTimestampMixin):
    __tablename__ = "workflow_executions"
    __table_args__ = (Index("ix_wf_exec_org_status", "organization_id", "status"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_rule_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    trigger_event: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="awaiting_approval", nullable=False)
    proposed_action_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIAgentRun(Base, UUIDTimestampMixin):
    __tablename__ = "ai_agent_runs"
    __table_args__ = (Index("ix_agent_runs_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_type: Mapped[str] = mapped_column(String(60), nullable=False)
    shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="completed", nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    recommendations_json: Mapped[list[dict]] = mapped_column(JSON, default=list, nullable=False)
    tools_invoked_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    token_usage_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    initiated_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class CargoInspection(Base, UUIDTimestampMixin):
    __tablename__ = "cargo_inspections"
    __table_args__ = (Index("ix_cargo_insp_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspector_name: Mapped[str] = mapped_column(String(160), nullable=False)
    inspection_stage: Mapped[str] = mapped_column(String(50), default="warehouse_receipt", nullable=False)
    seal_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    seal_intact: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    packaging_condition: Mapped[str] = mapped_column(String(40), default="intact", nullable=False)
    quantity_expected: Mapped[float | None] = mapped_column(Float, nullable=True)
    quantity_observed: Mapped[float | None] = mapped_column(Float, nullable=True)
    shortage_qty: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    damage_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    inspected_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class CargoIncident(Base, UUIDTimestampMixin):
    __tablename__ = "cargo_incidents"
    __table_args__ = (Index("ix_cargo_inc_org_status", "organization_id", "status"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspection_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cargo_inspections.id", ondelete="SET NULL"), nullable=True
    )
    incident_type: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    responsible_party: Mapped[str | None] = mapped_column(String(180), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    corrective_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False)
    resolved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class IoTDevice(Base, UUIDTimestampMixin):
    __tablename__ = "iot_devices"
    __table_args__ = (
        UniqueConstraint("organization_id", "device_uid", name="uq_org_iot_uid"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    device_uid: Mapped[str] = mapped_column(String(100), nullable=False)
    device_type: Mapped[str] = mapped_column(String(50), default="temp_humidity", nullable=False)
    assigned_shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    temp_min_c: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    temp_max_c: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    humidity_max_pct: Mapped[float] = mapped_column(Float, default=75.0, nullable=False)
    is_simulated_device: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    battery_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)


class TelemetryRecord(Base, UUIDTimestampMixin):
    __tablename__ = "telemetry_records"
    __table_args__ = (Index("ix_telem_ship_time", "shipment_id", "recorded_at"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    device_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("iot_devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    shock_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    door_open: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    excursion_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    excursion_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

