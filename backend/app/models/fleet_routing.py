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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import UUIDTimestampMixin, utcnow


class Vehicle(Base, UUIDTimestampMixin):
    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("organization_id", "registration_no", name="uq_org_vehicle_reg"),
        Index("ix_vehicles_org_transporter", "organization_id", "transporter_id"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    registration_no: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(60), default="truck", nullable=False)
    capacity_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    capacity_cbm: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Driver(Base, UUIDTimestampMixin):
    __tablename__ = "drivers"
    __table_args__ = (Index("ix_drivers_org_transporter", "organization_id", "transporter_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    license_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Facility(Base, UUIDTimestampMixin):
    __tablename__ = "facilities"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_org_facility_code"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(50), default="warehouse", nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    country_code: Mapped[str] = mapped_column(String(10), default="IN", nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    geofence_radius_m: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Geofence(Base, UUIDTimestampMixin):
    __tablename__ = "geofences"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    facility_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lng: Mapped[float] = mapped_column(Float, nullable=False)
    radius_meters: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)
    trigger_on_enter: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_on_exit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Route(Base, UUIDTimestampMixin):
    __tablename__ = "routes"
    __table_args__ = (Index("ix_routes_org_shipment", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    origin_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    destination_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    total_distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_duration_min: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    polyline_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    optimization_strategy: Mapped[str] = mapped_column(String(40), default="fastest", nullable=False)
    provider_used: Mapped[str] = mapped_column(String(60), default="local_haversine", nullable=False)
    assumptions_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", order_by="RouteStop.sequence_no"
    )


class RouteStop(Base, UUIDTimestampMixin):
    __tablename__ = "route_stops"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    route_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    stop_type: Mapped[str] = mapped_column(String(40), default="waypoint", nullable=False)
    facility_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )
    location_name: Mapped[str] = mapped_column(String(200), nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    window_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_arrival_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)

    route: Mapped["Route"] = relationship(back_populates="stops")


class TransportLeg(Base, UUIDTimestampMixin):
    __tablename__ = "transport_legs"
    __table_args__ = (Index("ix_legs_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    mode: Mapped[str] = mapped_column(String(30), default="road", nullable=False)
    transporter_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="SET NULL"), nullable=True
    )
    vehicle_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    driver_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )
    origin_name: Mapped[str] = mapped_column(String(200), nullable=False)
    destination_name: Mapped[str] = mapped_column(String(200), nullable=False)
    planned_departure: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_departure: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    planned_eta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    predicted_eta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_arrival: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)


class SubcontractAssignment(Base, UUIDTimestampMixin):
    __tablename__ = "subcontract_assignments"
    __table_args__ = (Index("ix_subcontract_org_ship", "organization_id", "shipment_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leg_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("transport_legs.id", ondelete="SET NULL"), nullable=True
    )
    primary_transporter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="CASCADE"), nullable=False
    )
    subcontracted_transporter_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transporters.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    driver_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )
    approval_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    unauthorized_flag: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DockSession(Base, UUIDTimestampMixin):
    __tablename__ = "dock_sessions"
    __table_args__ = (Index("ix_dock_org_fac", "organization_id", "facility_id"),)

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    facility_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dock_code: Mapped[str] = mapped_column(String(40), nullable=False)
    arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gate_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dock_assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    loading_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    loading_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gate_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    waiting_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    delay_cause: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False)

    waiting_records: Mapped[list["WaitingTimeRecord"]] = relationship(
        back_populates="dock_session", cascade="all, delete-orphan"
    )


class WaitingTimeRecord(Base, UUIDTimestampMixin):
    __tablename__ = "waiting_time_records"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dock_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("dock_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stage: Mapped[str] = mapped_column(String(50), nullable=False)
    duration_minutes: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sla_threshold_minutes: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    breached_sla: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    dock_session: Mapped["DockSession"] = relationship(back_populates="waiting_records")


class LocationObservation(Base, UUIDTimestampMixin):
    __tablename__ = "location_observations"
    __table_args__ = (
        Index("ix_loc_ship_time", "shipment_id", "observed_at"),
        UniqueConstraint("organization_id", "idempotency_key", name="uq_org_loc_idempotency"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shipment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float | None] = mapped_column(Float, nullable=True)
    heading: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_type: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    deviation_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    deviation_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

