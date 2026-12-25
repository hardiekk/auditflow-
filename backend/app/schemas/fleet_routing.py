from datetime import datetime

from pydantic import BaseModel, Field


class VehicleCreate(BaseModel):
    transporter_id: str | None = None
    registration_no: str = Field(min_length=2, max_length=80)
    vehicle_type: str = Field(default="truck", max_length=60)
    capacity_kg: float | None = Field(default=None, ge=0)
    capacity_cbm: float | None = Field(default=None, ge=0)


class DriverCreate(BaseModel):
    transporter_id: str | None = None
    full_name: str = Field(min_length=2, max_length=200)
    license_no: str | None = None
    phone: str | None = None


class TransportLegCreate(BaseModel):
    sequence_no: int = Field(default=1, ge=1)
    mode: str = Field(default="road", pattern="^(sea|air|road|rail|multimodal)$")
    transporter_id: str | None = None
    vehicle_id: str | None = None
    driver_id: str | None = None
    origin_name: str = Field(min_length=2, max_length=200)
    destination_name: str = Field(min_length=2, max_length=200)
    planned_departure: datetime | None = None
    planned_eta: datetime | None = None
    distance_km: float | None = Field(default=None, ge=0)


class SubcontractCreate(BaseModel):
    shipment_id: str
    leg_id: str | None = None
    primary_transporter_id: str
    subcontracted_transporter_id: str
    vehicle_id: str | None = None
    driver_id: str | None = None
    notes: str | None = None


class SubcontractApprovePayload(BaseModel):
    approval_status: str = Field(pattern="^(approved|rejected)$")
    notes: str | None = None


class RouteStopInput(BaseModel):
    location_name: str = Field(min_length=2, max_length=200)
    stop_type: str = Field(default="waypoint", max_length=40)
    lat: float | None = None
    lng: float | None = None


class RoutePlanRequest(BaseModel):
    shipment_id: str | None = None
    origin_name: str = Field(min_length=2, max_length=200)
    destination_name: str = Field(min_length=2, max_length=200)
    origin_lat: float | None = None
    origin_lng: float | None = None
    destination_lat: float | None = None
    destination_lng: float | None = None
    transport_mode: str = Field(default="road", pattern="^(sea|air|road|rail|multimodal)$")
    vehicle_type: str = Field(default="truck", max_length=60)
    stops: list[RouteStopInput] = Field(default_factory=list)
    save_strategy: str | None = None


class LocationObservationCreate(BaseModel):
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    vehicle_id: str | None = None
    speed_kmh: float | None = Field(default=None, ge=0)
    heading: float | None = None
    location_name: str | None = None
    source_type: str = Field(default="manual", pattern="^(gps|carrier_api|manual|demo_simulated)$")
    is_simulated: bool = False
    observed_at: datetime | None = None
    idempotency_key: str | None = None


class GeofenceCreate(BaseModel):
    facility_id: str | None = None
    name: str = Field(min_length=2, max_length=200)
    center_lat: float = Field(ge=-90.0, le=90.0)
    center_lng: float = Field(ge=-180.0, le=180.0)
    radius_meters: float = Field(default=500.0, gt=10)


class FacilityCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=60)
    facility_type: str = Field(default="warehouse", max_length=50)
    address: str | None = None
    country_code: str = Field(default="IN", max_length=10)
    lat: float | None = None
    lng: float | None = None
    geofence_radius_m: float = Field(default=500.0, gt=10)


class DockSessionCreate(BaseModel):
    facility_id: str
    shipment_id: str
    dock_code: str = Field(min_length=1, max_length=40)
    arrival_at: datetime | None = None
    gate_in_at: datetime | None = None
    dock_assigned_at: datetime | None = None
    loading_start_at: datetime | None = None
    loading_end_at: datetime | None = None
    gate_out_at: datetime | None = None
    dispatched_at: datetime | None = None
    waiting_minutes: float = Field(default=0.0, ge=0)
    delay_cause: str | None = None
    status: str = Field(default="scheduled", max_length=30)

