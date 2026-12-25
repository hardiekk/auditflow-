from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context
from app.core.database import get_db
from app.models.fleet_routing import (
    DockSession,
    Driver,
    Facility,
    Geofence,
    LocationObservation,
    Route,
    SubcontractAssignment,
    TransportLeg,
    Vehicle,
)
from app.models.operations import CustodyHandover, OperationalStatus, ShipmentEvent, Transporter
from app.models.shipment import Shipment
from app.models.verification import Finding, FindingStatus
from app.services.route_intelligence import predict_shipment_eta

router = APIRouter(prefix="/control-tower", tags=["Control Tower"])


@router.get("/summary")
def control_tower_summary(
    status: str | None = Query(None),
    transporter_id: str | None = Query(None),
    mode: str | None = Query(None),
    risk_level: str | None = Query(None),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization.id
    q = db.query(Shipment).filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
    if status:
        q = q.filter(Shipment.operational_status == status)
    if transporter_id:
        q = q.filter(Shipment.transporter_id == transporter_id)
    if mode:
        q = q.filter(Shipment.transport_mode == mode)
    if risk_level == "high":
        q = q.filter(Shipment.risk_score_cached >= 50)
    elif risk_level == "medium":
        q = q.filter(Shipment.risk_score_cached >= 20, Shipment.risk_score_cached < 50)
    elif risk_level == "low":
        q = q.filter(Shipment.risk_score_cached < 20)

    shipments = q.order_by(Shipment.updated_at.desc()).all()
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == org_id).all()
    }
    vehicles = {
        v.id: v.registration_no
        for v in db.query(Vehicle).filter(Vehicle.organization_id == org_id).all()
    }
    drivers = {
        d.id: d.full_name
        for d in db.query(Driver).filter(Driver.organization_id == org_id).all()
    }
    routes = (
        db.query(Route)
        .filter(Route.organization_id == org_id, Route.is_active.is_(True))
        .all()
    )
    route_by_ship = {r.shipment_id: r for r in routes if r.shipment_id}

    all_legs = db.query(TransportLeg).filter(TransportLeg.organization_id == org_id).all()
    legs_by_ship: dict[str, list[TransportLeg]] = {}
    for leg in all_legs:
        legs_by_ship.setdefault(leg.shipment_id, []).append(leg)

    all_obs = (
        db.query(LocationObservation)
        .filter(LocationObservation.organization_id == org_id)
        .order_by(LocationObservation.observed_at.desc())
        .all()
    )
    latest_obs_by_ship: dict[str, LocationObservation] = {}
    for o in all_obs:
        if o.shipment_id not in latest_obs_by_ship:
            latest_obs_by_ship[o.shipment_id] = o

    open_findings = (
        db.query(Finding)
        .filter(
            Finding.organization_id == org_id,
            Finding.status.in_(
                [FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value]
            ),
        )
        .all()
    )
    findings_by_ship: dict[str, int] = {}
    for f in open_findings:
        findings_by_ship[f.shipment_id] = findings_by_ship.get(f.shipment_id, 0) + 1

    custody_all = db.query(CustodyHandover).filter(CustodyHandover.organization_id == org_id).all()
    custody_by_ship: dict[str, list[CustodyHandover]] = {}
    for c in custody_all:
        custody_by_ship.setdefault(c.shipment_id, []).append(c)

    dock_all = db.query(DockSession).filter(DockSession.organization_id == org_id).all()
    dock_by_ship: dict[str, list[DockSession]] = {}
    for d in dock_all:
        dock_by_ship.setdefault(d.shipment_id, []).append(d)

    subcontracts = (
        db.query(SubcontractAssignment)
        .filter(
            SubcontractAssignment.organization_id == org_id,
            SubcontractAssignment.unauthorized_flag.is_(True),
        )
        .all()
    )

    now = datetime.now(UTC)
    stale_gps_cutoff = now - timedelta(hours=6)

    markers = []
    deviation_alerts = []
    stale_gps_shipments = []
    delayed_shipments = []
    high_risk_shipments = []

    for s in shipments:
        rt = route_by_ship.get(s.id)
        obs = latest_obs_by_ship.get(s.id)
        legs = legs_by_ship.get(s.id, [])
        docks = dock_by_ship.get(s.id, [])
        eta_info = predict_shipment_eta(
            shipment=s, latest_obs=obs, route=rt, legs=legs, dock_sessions=docks
        )
        primary_leg = legs[0] if legs else None

        marker_lat = obs.lat if obs else (rt.origin_json.get("lat") if rt and rt.origin_json else None)
        marker_lng = obs.lng if obs else (rt.origin_json.get("lng") if rt and rt.origin_json else None)

        item = {
            "shipment_id": s.id,
            "reference_number": s.reference_number,
            "customer_name": s.customer_name or s.importer_name,
            "origin": s.origin_country,
            "destination": s.destination_country,
            "operational_status": s.operational_status,
            "verification_status": s.status,
            "transport_mode": s.transport_mode,
            "transporter_name": transporters.get(s.transporter_id) if s.transporter_id else None,
            "vehicle_reg": vehicles.get(primary_leg.vehicle_id) if primary_leg and primary_leg.vehicle_id else None,
            "driver_name": drivers.get(primary_leg.driver_id) if primary_leg and primary_leg.driver_id else None,
            "risk_score": s.risk_score_cached,
            "open_exceptions": findings_by_ship.get(s.id, 0),
            "custody_count": len(custody_by_ship.get(s.id, [])),
            "lat": marker_lat,
            "lng": marker_lng,
            "location_name": obs.location_name if obs else s.origin_country,
            "location_source": obs.source_type if obs else "untracked",
            "is_simulated": bool(obs.is_simulated) if obs else False,
            "last_ping_at": obs.observed_at.isoformat() if obs else None,
            "deviation_flag": bool(obs.deviation_flag) if obs else False,
            "deviation_km": obs.deviation_km if obs else None,
            "polyline": rt.polyline_json if rt else [],
            "origin_coords": rt.origin_json if rt else None,
            "destination_coords": rt.destination_json if rt else None,
            **eta_info,
        }
        markers.append(item)

        if obs and obs.deviation_flag:
            deviation_alerts.append(item)
        if s.operational_status == OperationalStatus.IN_TRANSIT.value:
            obs_time = (
                obs.observed_at.replace(tzinfo=UTC)
                if obs and obs.observed_at.tzinfo is None
                else (obs.observed_at if obs else None)
            )
            if not obs_time or obs_time < stale_gps_cutoff:
                stale_gps_shipments.append(item)
        if s.operational_status == OperationalStatus.DELAYED.value or eta_info["delay_risk"] == "high":
            delayed_shipments.append(item)
        if (s.risk_score_cached or 0) >= 50:
            high_risk_shipments.append(item)

    facilities = (
        db.query(Facility)
        .filter(Facility.organization_id == org_id, Facility.is_active.is_(True))
        .all()
    )
    geofences = (
        db.query(Geofence)
        .filter(Geofence.organization_id == org_id, Geofence.is_active.is_(True))
        .all()
    )
    recent_feed = (
        db.query(ShipmentEvent, Shipment.reference_number)
        .join(Shipment, Shipment.id == ShipmentEvent.shipment_id)
        .filter(ShipmentEvent.organization_id == org_id)
        .order_by(ShipmentEvent.occurred_at.desc())
        .limit(15)
        .all()
    )

    return {
        "counts": {
            "monitored_shipments": len(markers),
            "in_transit": sum(1 for m in markers if m["operational_status"] == "in_transit"),
            "delayed": len(delayed_shipments),
            "high_risk": len(high_risk_shipments),
            "route_deviations": len(deviation_alerts),
            "stale_gps": len(stale_gps_shipments),
            "unauthorized_subcontracts": len(subcontracts),
        },
        "tracking_disclaimer": (
            "Live GPS tracking requires an authorized GPS/carrier integration. "
            "Observations marked 'Simulated' or 'Manual' are non-live telemetry records."
        ),
        "shipments": markers,
        "facilities": [
            {
                "id": f.id,
                "name": f.name,
                "code": f.code,
                "facility_type": f.facility_type,
                "lat": f.lat,
                "lng": f.lng,
            }
            for f in facilities
            if f.lat is not None and f.lng is not None
        ],
        "geofences": [
            {
                "id": g.id,
                "name": g.name,
                "center_lat": g.center_lat,
                "center_lng": g.center_lng,
                "radius_meters": g.radius_meters,
            }
            for g in geofences
        ],
        "panels": {
            "delayed": delayed_shipments,
            "high_risk": high_risk_shipments,
            "deviations": deviation_alerts,
            "stale_gps": stale_gps_shipments,
            "live_feed": [
                {
                    "id": ev.id,
                    "shipment_id": ev.shipment_id,
                    "shipment_reference": ref,
                    "title": ev.title,
                    "event_type": ev.event_type,
                    "occurred_at": ev.occurred_at,
                }
                for ev, ref in recent_feed
            ],
        },
    }

