"""stage2_control_tower_routing

Revision ID: 20261225_02
Revises: 20261225_01
Create Date: 2026-12-25 11:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261225_02"
down_revision: str | None = "20261225_01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vehicles",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("registration_no", sa.String(length=80), nullable=False),
        sa.Column("vehicle_type", sa.String(length=60), nullable=False),
        sa.Column("capacity_kg", sa.Float(), nullable=True),
        sa.Column("capacity_cbm", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "registration_no", name="uq_org_vehicle_reg"),
    )
    op.create_index("ix_vehicles_org_transporter", "vehicles", ["organization_id", "transporter_id"])
    op.create_index(op.f("ix_vehicles_organization_id"), "vehicles", ["organization_id"])
    op.create_index(op.f("ix_vehicles_transporter_id"), "vehicles", ["transporter_id"])

    op.create_table(
        "drivers",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("license_no", sa.String(length=100), nullable=True),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_drivers_org_transporter", "drivers", ["organization_id", "transporter_id"])
    op.create_index(op.f("ix_drivers_organization_id"), "drivers", ["organization_id"])
    op.create_index(op.f("ix_drivers_transporter_id"), "drivers", ["transporter_id"])

    op.create_table(
        "facilities",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("facility_type", sa.String(length=50), nullable=False),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("country_code", sa.String(length=10), nullable=False),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("geofence_radius_m", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "code", name="uq_org_facility_code"),
    )
    op.create_index(op.f("ix_facilities_organization_id"), "facilities", ["organization_id"])

    op.create_table(
        "geofences",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("center_lat", sa.Float(), nullable=False),
        sa.Column("center_lng", sa.Float(), nullable=False),
        sa.Column("radius_meters", sa.Float(), nullable=False),
        sa.Column("trigger_on_enter", sa.Boolean(), nullable=False),
        sa.Column("trigger_on_exit", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_geofences_facility_id"), "geofences", ["facility_id"])
    op.create_index(op.f("ix_geofences_organization_id"), "geofences", ["organization_id"])

    op.create_table(
        "routes",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("origin_json", sa.JSON(), nullable=False),
        sa.Column("destination_json", sa.JSON(), nullable=False),
        sa.Column("total_distance_km", sa.Float(), nullable=False),
        sa.Column("estimated_duration_min", sa.Float(), nullable=False),
        sa.Column("estimated_cost", sa.Float(), nullable=True),
        sa.Column("polyline_json", sa.JSON(), nullable=False),
        sa.Column("optimization_strategy", sa.String(length=40), nullable=False),
        sa.Column("provider_used", sa.String(length=60), nullable=False),
        sa.Column("assumptions_json", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_routes_org_shipment", "routes", ["organization_id", "shipment_id"])
    op.create_index(op.f("ix_routes_organization_id"), "routes", ["organization_id"])
    op.create_index(op.f("ix_routes_shipment_id"), "routes", ["shipment_id"])

    op.create_table(
        "route_stops",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("route_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("stop_type", sa.String(length=40), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=True),
        sa.Column("location_name", sa.String(length=200), nullable=False),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_arrival_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["route_id"], ["routes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_route_stops_organization_id"), "route_stops", ["organization_id"])
    op.create_index(op.f("ix_route_stops_route_id"), "route_stops", ["route_id"])

    op.create_table(
        "transport_legs",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=30), nullable=False),
        sa.Column("transporter_id", sa.String(length=36), nullable=True),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("driver_id", sa.String(length=36), nullable=True),
        sa.Column("origin_name", sa.String(length=200), nullable=False),
        sa.Column("destination_name", sa.String(length=200), nullable=False),
        sa.Column("planned_departure", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_departure", sa.DateTime(timezone=True), nullable=True),
        sa.Column("planned_eta", sa.DateTime(timezone=True), nullable=True),
        sa.Column("predicted_eta", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_arrival", sa.DateTime(timezone=True), nullable=True),
        sa.Column("distance_km", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["transporter_id"], ["transporters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_legs_org_ship", "transport_legs", ["organization_id", "shipment_id"])
    op.create_index(op.f("ix_transport_legs_organization_id"), "transport_legs", ["organization_id"])
    op.create_index(op.f("ix_transport_legs_shipment_id"), "transport_legs", ["shipment_id"])

    op.create_table(
        "subcontract_assignments",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("leg_id", sa.String(length=36), nullable=True),
        sa.Column("primary_transporter_id", sa.String(length=36), nullable=False),
        sa.Column("subcontracted_transporter_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("driver_id", sa.String(length=36), nullable=True),
        sa.Column("approval_status", sa.String(length=30), nullable=False),
        sa.Column("approved_by_id", sa.String(length=36), nullable=True),
        sa.Column("unauthorized_flag", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["driver_id"], ["drivers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["leg_id"], ["transport_legs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["primary_transporter_id"], ["transporters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["subcontracted_transporter_id"], ["transporters.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subcontract_org_ship", "subcontract_assignments", ["organization_id", "shipment_id"])
    op.create_index(op.f("ix_subcontract_assignments_organization_id"), "subcontract_assignments", ["organization_id"])
    op.create_index(op.f("ix_subcontract_assignments_shipment_id"), "subcontract_assignments", ["shipment_id"])

    op.create_table(
        "dock_sessions",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("facility_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("dock_code", sa.String(length=40), nullable=False),
        sa.Column("arrival_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("gate_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dock_assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("loading_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("loading_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("gate_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("waiting_minutes", sa.Float(), nullable=False),
        sa.Column("delay_cause", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["facility_id"], ["facilities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dock_org_fac", "dock_sessions", ["organization_id", "facility_id"])
    op.create_index(op.f("ix_dock_sessions_facility_id"), "dock_sessions", ["facility_id"])
    op.create_index(op.f("ix_dock_sessions_organization_id"), "dock_sessions", ["organization_id"])
    op.create_index(op.f("ix_dock_sessions_shipment_id"), "dock_sessions", ["shipment_id"])

    op.create_table(
        "waiting_time_records",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("dock_session_id", sa.String(length=36), nullable=False),
        sa.Column("stage", sa.String(length=50), nullable=False),
        sa.Column("duration_minutes", sa.Float(), nullable=False),
        sa.Column("sla_threshold_minutes", sa.Float(), nullable=False),
        sa.Column("breached_sla", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["dock_session_id"], ["dock_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_waiting_time_records_dock_session_id"), "waiting_time_records", ["dock_session_id"])
    op.create_index(op.f("ix_waiting_time_records_organization_id"), "waiting_time_records", ["organization_id"])

    op.create_table(
        "location_observations",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("shipment_id", sa.String(length=36), nullable=False),
        sa.Column("vehicle_id", sa.String(length=36), nullable=True),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("speed_kmh", sa.Float(), nullable=True),
        sa.Column("heading", sa.Float(), nullable=True),
        sa.Column("location_name", sa.String(length=200), nullable=True),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("deviation_km", sa.Float(), nullable=True),
        sa.Column("deviation_flag", sa.Boolean(), nullable=False),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shipment_id"], ["shipments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_org_loc_idempotency"),
    )
    op.create_index("ix_loc_ship_time", "location_observations", ["shipment_id", "observed_at"])
    op.create_index(op.f("ix_location_observations_organization_id"), "location_observations", ["organization_id"])
    op.create_index(op.f("ix_location_observations_shipment_id"), "location_observations", ["shipment_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_location_observations_shipment_id"), table_name="location_observations")
    op.drop_index(op.f("ix_location_observations_organization_id"), table_name="location_observations")
    op.drop_index("ix_loc_ship_time", table_name="location_observations")
    op.drop_table("location_observations")

    op.drop_index(op.f("ix_waiting_time_records_organization_id"), table_name="waiting_time_records")
    op.drop_index(op.f("ix_waiting_time_records_dock_session_id"), table_name="waiting_time_records")
    op.drop_table("waiting_time_records")

    op.drop_index(op.f("ix_dock_sessions_shipment_id"), table_name="dock_sessions")
    op.drop_index(op.f("ix_dock_sessions_organization_id"), table_name="dock_sessions")
    op.drop_index(op.f("ix_dock_sessions_facility_id"), table_name="dock_sessions")
    op.drop_index("ix_dock_org_fac", table_name="dock_sessions")
    op.drop_table("dock_sessions")

    op.drop_index(op.f("ix_subcontract_assignments_shipment_id"), table_name="subcontract_assignments")
    op.drop_index(op.f("ix_subcontract_assignments_organization_id"), table_name="subcontract_assignments")
    op.drop_index("ix_subcontract_org_ship", table_name="subcontract_assignments")
    op.drop_table("subcontract_assignments")

    op.drop_index(op.f("ix_transport_legs_shipment_id"), table_name="transport_legs")
    op.drop_index(op.f("ix_transport_legs_organization_id"), table_name="transport_legs")
    op.drop_index("ix_legs_org_ship", table_name="transport_legs")
    op.drop_table("transport_legs")

    op.drop_index(op.f("ix_route_stops_route_id"), table_name="route_stops")
    op.drop_index(op.f("ix_route_stops_organization_id"), table_name="route_stops")
    op.drop_table("route_stops")

    op.drop_index(op.f("ix_routes_shipment_id"), table_name="routes")
    op.drop_index(op.f("ix_routes_organization_id"), table_name="routes")
    op.drop_index("ix_routes_org_shipment", table_name="routes")
    op.drop_table("routes")

    op.drop_index(op.f("ix_geofences_organization_id"), table_name="geofences")
    op.drop_index(op.f("ix_geofences_facility_id"), table_name="geofences")
    op.drop_table("geofences")

    op.drop_index(op.f("ix_facilities_organization_id"), table_name="facilities")
    op.drop_table("facilities")

    op.drop_index(op.f("ix_drivers_transporter_id"), table_name="drivers")
    op.drop_index(op.f("ix_drivers_organization_id"), table_name="drivers")
    op.drop_index("ix_drivers_org_transporter", table_name="drivers")
    op.drop_table("drivers")

    op.drop_index(op.f("ix_vehicles_transporter_id"), table_name="vehicles")
    op.drop_index(op.f("ix_vehicles_organization_id"), table_name="vehicles")
    op.drop_index("ix_vehicles_org_transporter", table_name="vehicles")
    op.drop_table("vehicles")

