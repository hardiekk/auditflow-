from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.integrations.routing.service import (
    geocode_address,
    plan_and_compare_routes,
    resolve_coordinates,
)
from app.models.auth import RoleName
from app.models.ecosystem_stage5 import IntegrationConnector, IntegrationLog
from app.models.fleet_routing import Geofence, LocationObservation, Route, RouteStop, Vehicle
from app.models.intelligence_stage4 import IoTDevice
from app.models.shipment import Shipment
from app.schemas.fleet_routing import GeofenceCreate, LocationObservationCreate, RoutePlanRequest
from app.services.audit import record_audit_event
from app.services.route_intelligence import evaluate_location_observation

router = APIRouter(tags=["Routing & Live Tracking"])


@router.post("/routes/plan")
def plan_routes(
    payload: RoutePlanRequest,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    o_coords = (
        (payload.origin_lat, payload.origin_lng)
        if payload.origin_lat is not None and payload.origin_lng is not None
        else resolve_coordinates(payload.origin_name)
    )
    d_coords = (
        (payload.destination_lat, payload.destination_lng)
        if payload.destination_lat is not None and payload.destination_lng is not None
        else resolve_coordinates(payload.destination_name)
    )
    options = plan_and_compare_routes(
        origin_name=payload.origin_name,
        destination_name=payload.destination_name,
        origin_coords=o_coords,
        destination_coords=d_coords,
        stops=[s.model_dump() for s in payload.stops],
        transport_mode=payload.transport_mode,
        vehicle_type=payload.vehicle_type,
    )

    saved_route_id = None
    if payload.shipment_id and payload.save_strategy:
        sh = (
            db.query(Shipment)
            .filter(
                Shipment.id == payload.shipment_id,
                Shipment.organization_id == ctx.organization.id,
            )
            .first()
        )
        if not sh:
            raise HTTPException(status_code=404, detail="Shipment not found.")

        chosen = next((o for o in options if o.strategy == payload.save_strategy), options[0])
        db.query(Route).filter(
            Route.shipment_id == sh.id, Route.organization_id == ctx.organization.id
        ).update({"is_active": False}, synchronize_session=False)

        rt = Route(
            organization_id=ctx.organization.id,
            shipment_id=sh.id,
            name=chosen.name,
            origin_json={"name": payload.origin_name, "lat": o_coords[0], "lng": o_coords[1]},
            destination_json={"name": payload.destination_name, "lat": d_coords[0], "lng": d_coords[1]},
            total_distance_km=chosen.distance_km,
            estimated_duration_min=chosen.duration_min,
            estimated_cost=chosen.estimated_cost,
            polyline_json=chosen.polyline,
            optimization_strategy=chosen.strategy,
            provider_used=chosen.provider_used,
            assumptions_json=chosen.assumptions,
            is_active=True,
        )
        db.add(rt)
        db.flush()
        for st in chosen.stops:
            db.add(
                RouteStop(
                    organization_id=ctx.organization.id,
                    route_id=rt.id,
                    sequence_no=st["sequence_no"],
                    stop_type=st["stop_type"],
                    location_name=st["location_name"],
                    lat=st["lat"],
                    lng=st["lng"],
                    status="pending",
                )
            )
        record_audit_event(
            db,
            action="route.assigned",
            entity_type="route",
            entity_id=rt.id,
            organization_id=ctx.organization.id,
            user_id=ctx.user.id,
            after_state={"shipment_id": sh.id, "strategy": chosen.strategy},
        )
        db.commit()
        saved_route_id = rt.id

    return {
        "saved_route_id": saved_route_id,
        "origin": {"name": payload.origin_name, "lat": o_coords[0], "lng": o_coords[1]},
        "destination": {"name": payload.destination_name, "lat": d_coords[0], "lng": d_coords[1]},
        "options": [
            {
                "strategy": o.strategy,
                "name": o.name,
                "distance_km": o.distance_km,
                "duration_min": o.duration_min,
                "estimated_cost": o.estimated_cost,
                "stops": o.stops,
                "polyline": o.polyline,
                "provider_used": o.provider_used,
                "suitability": o.suitability,
                "assumptions": o.assumptions,
            }
            for o in options
        ],
    }


@router.get("/routes")
def list_routes(
    shipment_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(Route).filter(Route.organization_id == ctx.organization.id, Route.is_active.is_(True))
    if shipment_id:
        q = q.filter(Route.shipment_id == shipment_id)
    rows = q.order_by(Route.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "shipment_id": r.shipment_id,
            "name": r.name,
            "origin": r.origin_json,
            "destination": r.destination_json,
            "total_distance_km": r.total_distance_km,
            "estimated_duration_min": r.estimated_duration_min,
            "estimated_cost": r.estimated_cost,
            "polyline": r.polyline_json,
            "optimization_strategy": r.optimization_strategy,
            "provider_used": r.provider_used,
            "assumptions": r.assumptions_json,
            "stops": [
                {
                    "id": s.id,
                    "sequence_no": s.sequence_no,
                    "stop_type": s.stop_type,
                    "location_name": s.location_name,
                    "lat": s.lat,
                    "lng": s.lng,
                    "status": s.status,
                }
                for s in r.stops
            ],
        }
        for r in rows
    ]


@router.get("/shipments/{shipment_id}/locations")
def list_shipment_locations(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    sh = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not sh:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    return (
        db.query(LocationObservation)
        .filter(
            LocationObservation.shipment_id == sh.id,
            LocationObservation.organization_id == ctx.organization.id,
        )
        .order_by(LocationObservation.observed_at.asc())
        .all()
    )


@router.post("/shipments/{shipment_id}/locations", status_code=status.HTTP_201_CREATED)
def record_location_observation(
    shipment_id: str,
    payload: LocationObservationCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    sh = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not sh:
        raise HTTPException(status_code=404, detail="Shipment not found.")

    if payload.idempotency_key:
        dup = (
            db.query(LocationObservation)
            .filter(
                LocationObservation.organization_id == ctx.organization.id,
                LocationObservation.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if dup:
            return {"observation": dup, "alerts": []}

    observed_at = payload.observed_at or datetime.now(UTC)
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    if observed_at > datetime.now(UTC) + timedelta(minutes=5):
        raise HTTPException(
            status_code=422,
            detail="Invalid observation timestamp: cannot be more than 5 minutes in the future.",
        )

    obs = LocationObservation(
        organization_id=ctx.organization.id,
        shipment_id=sh.id,
        vehicle_id=payload.vehicle_id,
        lat=payload.lat,
        lng=payload.lng,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        location_name=payload.location_name,
        source_type=payload.source_type,
        is_simulated=payload.is_simulated or payload.source_type == "demo_simulated",
        observed_at=observed_at,
        idempotency_key=payload.idempotency_key,
    )
    db.add(obs)
    db.flush()

    alerts = evaluate_location_observation(db, shipment=sh, obs=obs)
    db.commit()
    db.refresh(obs)
    return {"observation": obs, "alerts": alerts}


@router.get("/locations/recent")
def list_recent_locations(
    shipment_id: str | None = Query(None),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = (
        db.query(LocationObservation, Shipment.reference_number)
        .join(Shipment, Shipment.id == LocationObservation.shipment_id)
        .filter(LocationObservation.organization_id == ctx.organization.id)
    )
    if shipment_id:
        q = q.filter(LocationObservation.shipment_id == shipment_id)
    rows = q.order_by(LocationObservation.observed_at.desc()).limit(100).all()
    return [
        {
            "id": o.id,
            "shipment_id": o.shipment_id,
            "shipment_reference": ref,
            "lat": o.lat,
            "lng": o.lng,
            "speed_kmh": o.speed_kmh,
            "location_name": o.location_name,
            "source_type": o.source_type,
            "is_simulated": o.is_simulated,
            "observed_at": o.observed_at,
            "deviation_km": o.deviation_km,
            "deviation_flag": o.deviation_flag,
        }
        for o, ref in rows
    ]


@router.get("/geofences")
def list_geofences(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return (
        db.query(Geofence)
        .filter(Geofence.organization_id == ctx.organization.id)
        .order_by(Geofence.name.asc())
        .all()
    )


@router.post("/geofences", status_code=status.HTTP_201_CREATED)
def create_geofence(
    payload: GeofenceCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    gf = Geofence(
        organization_id=ctx.organization.id,
        facility_id=payload.facility_id,
        name=payload.name.strip(),
        center_lat=payload.center_lat,
        center_lng=payload.center_lng,
        radius_meters=payload.radius_meters,
    )
    db.add(gf)
    db.commit()
    db.refresh(gf)
    return gf


class TelematicsWebhookPayload(BaseModel):
    shipment_id: str | None = None
    device_uid: str | None = None
    vehicle_registration: str | None = None
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    speed_kmh: float | None = Field(default=None, ge=0.0)
    heading: float | None = None
    location_name: str | None = None
    observed_at: datetime | None = None
    idempotency_key: str = Field(min_length=3, max_length=120)
    connector_id: str | None = None
    is_simulated: bool = False


@router.get("/routes/geocode")
def geocode_endpoint(
    address: str = Query(..., min_length=2),
    prefer_google: bool = Query(False),
    ctx: CurrentContext = Depends(get_current_context),
):
    res = geocode_address(address, prefer_google=prefer_google)
    return {
        "address": address,
        "lat": res.lat,
        "lng": res.lng,
        "source": res.source,
        "error": res.error,
    }


@router.post("/telematics/webhook", status_code=status.HTTP_201_CREATED)
async def ingest_telematics_webhook(
    payload: TelematicsWebhookPayload,
    request: Request,
    x_auditflow_signature: str | None = Header(default=None),
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    """Authenticated GPS/telematics webhook ingestion with device lookup, timestamp validation & dedup."""
    org_id = ctx.organization.id
    if payload.connector_id:
        import hashlib
        import hmac

        conn = (
            db.query(IntegrationConnector)
            .filter(
                IntegrationConnector.id == payload.connector_id,
                IntegrationConnector.organization_id == org_id,
            )
            .first()
        )
        if not conn:
            raise HTTPException(status_code=404, detail="Telematics connector not found.")
        if conn.webhook_secret_hash:
            raw_body = await request.body()
            expected = hmac.new(
                conn.webhook_secret_hash.encode("utf-8"), raw_body, hashlib.sha256
            ).hexdigest()
            if not (x_auditflow_signature and hmac.compare_digest(expected, x_auditflow_signature)):
                raise HTTPException(status_code=401, detail="Invalid telematics HMAC signature.")

    dup = (
        db.query(LocationObservation)
        .filter(
            LocationObservation.organization_id == org_id,
            LocationObservation.idempotency_key == payload.idempotency_key,
        )
        .first()
    )
    if dup:
        return {"deduplicated": True, "observation_id": dup.id, "alerts": []}

    observed_at = payload.observed_at or datetime.now(UTC)
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=UTC)
    now_utc = datetime.now(UTC)
    if observed_at > now_utc + timedelta(minutes=5):
        raise HTTPException(status_code=422, detail="Observation timestamp cannot be in the future.")
    stale = (now_utc - observed_at) > timedelta(hours=6)

    resolved_shipment_id = payload.shipment_id
    resolved_vehicle_id = None
    simulated = payload.is_simulated

    if payload.device_uid:
        dev = (
            db.query(IoTDevice)
            .filter(IoTDevice.organization_id == org_id, IoTDevice.device_uid == payload.device_uid)
            .first()
        )
        if not dev:
            raise HTTPException(status_code=404, detail="Registered GPS/IoT device UID not found.")
        resolved_shipment_id = resolved_shipment_id or dev.assigned_shipment_id
        simulated = simulated or dev.is_simulated_device
        dev.last_seen_at = observed_at

    if payload.vehicle_registration:
        veh = (
            db.query(Vehicle)
            .filter(
                Vehicle.organization_id == org_id,
                Vehicle.registration_no == payload.vehicle_registration,
            )
            .first()
        )
        if veh:
            resolved_vehicle_id = veh.id

    if not resolved_shipment_id:
        raise HTTPException(status_code=400, detail="Shipment could not be resolved from device or payload.")

    sh = (
        db.query(Shipment)
        .filter(Shipment.id == resolved_shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    if not sh:
        raise HTTPException(status_code=404, detail="Target shipment not found.")

    obs = LocationObservation(
        organization_id=org_id,
        shipment_id=sh.id,
        vehicle_id=resolved_vehicle_id,
        lat=payload.lat,
        lng=payload.lng,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        location_name=payload.location_name,
        source_type="demo_simulated" if simulated else "gps",
        is_simulated=simulated,
        observed_at=observed_at,
        idempotency_key=payload.idempotency_key,
    )
    db.add(obs)
    db.flush()
    alerts = evaluate_location_observation(db, shipment=sh, obs=obs)
    if payload.connector_id:
        db.add(
            IntegrationLog(
                organization_id=org_id,
                connector_id=payload.connector_id,
                event_type="telematics_ping",
                idempotency_key=payload.idempotency_key,
                signature_valid=True,
                status="processed",
                payload_summary=f"Shipment {sh.reference_number} ({obs.lat:.4f}, {obs.lng:.4f})",
            )
        )
    db.commit()
    db.refresh(obs)
    return {
        "deduplicated": False,
        "observation_id": obs.id,
        "stale": stale,
        "is_simulated": obs.is_simulated,
        "deviation_flag": obs.deviation_flag,
        "deviation_km": obs.deviation_km,
        "alerts": alerts,
    }

