from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.integrations.routing.service import resolve_coordinates
from app.models.auth import RoleName
from app.models.fleet_routing import DockSession, Facility, Geofence, WaitingTimeRecord
from app.models.shipment import Shipment
from app.schemas.fleet_routing import DockSessionCreate, FacilityCreate
from app.services.audit import record_audit_event
from app.services.delay_service import compute_delay_intelligence

router = APIRouter(tags=["Warehouses & Delays"])


@router.get("/facilities")
def list_facilities(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    return (
        db.query(Facility)
        .filter(Facility.organization_id == ctx.organization.id)
        .order_by(Facility.name.asc())
        .all()
    )


@router.post("/facilities", status_code=status.HTTP_201_CREATED)
def create_facility(
    payload: FacilityCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    dup = (
        db.query(Facility)
        .filter(Facility.organization_id == ctx.organization.id, Facility.code == code)
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Facility code already exists.")

    lat, lng = resolve_coordinates(
        payload.address or payload.name, payload.lat, payload.lng
    )
    fac = Facility(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        code=code,
        facility_type=payload.facility_type,
        address=payload.address,
        country_code=payload.country_code.upper(),
        lat=lat,
        lng=lng,
        geofence_radius_m=payload.geofence_radius_m,
    )
    db.add(fac)
    db.flush()

    db.add(
        Geofence(
            organization_id=ctx.organization.id,
            facility_id=fac.id,
            name=f"{fac.name} Geofence",
            center_lat=lat,
            center_lng=lng,
            radius_meters=payload.geofence_radius_m,
        )
    )
    record_audit_event(
        db,
        action="facility.created",
        entity_type="facility",
        entity_id=fac.code,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(fac)
    return fac


@router.get("/dock-sessions")
def list_dock_sessions(
    facility_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = (
        db.query(DockSession, Facility.name, Shipment.reference_number)
        .join(Facility, Facility.id == DockSession.facility_id)
        .join(Shipment, Shipment.id == DockSession.shipment_id)
        .filter(DockSession.organization_id == ctx.organization.id)
    )
    if facility_id:
        q = q.filter(DockSession.facility_id == facility_id)
    rows = q.order_by(DockSession.created_at.desc()).limit(100).all()
    return [
        {
            "id": ds.id,
            "facility_id": ds.facility_id,
            "facility_name": fname,
            "shipment_id": ds.shipment_id,
            "shipment_reference": sref,
            "dock_code": ds.dock_code,
            "waiting_minutes": ds.waiting_minutes,
            "delay_cause": ds.delay_cause,
            "status": ds.status,
            "arrival_at": ds.arrival_at,
            "gate_in_at": ds.gate_in_at,
            "gate_out_at": ds.gate_out_at,
        }
        for ds, fname, sref in rows
    ]


@router.post("/dock-sessions", status_code=status.HTTP_201_CREATED)
def create_dock_session(
    payload: DockSessionCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    fac = (
        db.query(Facility)
        .filter(
            Facility.id == payload.facility_id,
            Facility.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not found.")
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

    ds = DockSession(
        organization_id=ctx.organization.id,
        facility_id=fac.id,
        shipment_id=sh.id,
        dock_code=payload.dock_code,
        arrival_at=payload.arrival_at,
        gate_in_at=payload.gate_in_at,
        dock_assigned_at=payload.dock_assigned_at,
        loading_start_at=payload.loading_start_at,
        loading_end_at=payload.loading_end_at,
        gate_out_at=payload.gate_out_at,
        dispatched_at=payload.dispatched_at,
        waiting_minutes=payload.waiting_minutes,
        delay_cause=payload.delay_cause,
        status=payload.status,
    )
    db.add(ds)
    db.flush()
    if payload.waiting_minutes > 0:
        db.add(
            WaitingTimeRecord(
                organization_id=ctx.organization.id,
                dock_session_id=ds.id,
                stage="gate_wait",
                duration_minutes=payload.waiting_minutes,
                sla_threshold_minutes=45.0,
                breached_sla=payload.waiting_minutes > 45.0,
            )
        )
    db.commit()
    db.refresh(ds)
    return ds


@router.get("/delays/analytics")
def delay_analytics(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return compute_delay_intelligence(db, ctx.organization.id)

