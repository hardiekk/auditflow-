from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.fleet_routing import Driver, SubcontractAssignment, TransportLeg, Vehicle
from app.models.operations import Transporter
from app.models.shipment import Shipment
from app.schemas.fleet_routing import (
    DriverCreate,
    SubcontractApprovePayload,
    SubcontractCreate,
    TransportLegCreate,
    VehicleCreate,
)
from app.services.audit import record_audit_event

router = APIRouter(tags=["Fleet & Subcontracting"])


@router.get("/vehicles")
def list_vehicles(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == ctx.organization.id).all()
    }
    rows = (
        db.query(Vehicle)
        .filter(Vehicle.organization_id == ctx.organization.id)
        .order_by(Vehicle.registration_no.asc())
        .all()
    )
    return [
        {
            "id": v.id,
            "transporter_id": v.transporter_id,
            "transporter_name": transporters.get(v.transporter_id) if v.transporter_id else None,
            "registration_no": v.registration_no,
            "vehicle_type": v.vehicle_type,
            "capacity_kg": v.capacity_kg,
            "capacity_cbm": v.capacity_cbm,
            "is_active": v.is_active,
        }
        for v in rows
    ]


@router.post("/vehicles", status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    reg = payload.registration_no.strip().upper()
    dup = (
        db.query(Vehicle)
        .filter(Vehicle.organization_id == ctx.organization.id, Vehicle.registration_no == reg)
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Vehicle registration already exists.")

    veh = Vehicle(
        organization_id=ctx.organization.id,
        transporter_id=payload.transporter_id,
        registration_no=reg,
        vehicle_type=payload.vehicle_type,
        capacity_kg=payload.capacity_kg,
        capacity_cbm=payload.capacity_cbm,
    )
    db.add(veh)
    record_audit_event(
        db,
        action="vehicle.created",
        entity_type="vehicle",
        entity_id=reg,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"registration_no": reg, "vehicle_type": payload.vehicle_type},
    )
    db.commit()
    db.refresh(veh)
    return veh


@router.get("/drivers")
def list_drivers(ctx: CurrentContext = Depends(get_current_context), db: Session = Depends(get_db)):
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == ctx.organization.id).all()
    }
    rows = (
        db.query(Driver)
        .filter(Driver.organization_id == ctx.organization.id)
        .order_by(Driver.full_name.asc())
        .all()
    )
    return [
        {
            "id": d.id,
            "transporter_id": d.transporter_id,
            "transporter_name": transporters.get(d.transporter_id) if d.transporter_id else None,
            "full_name": d.full_name,
            "license_no": d.license_no,
            "phone": d.phone,
            "is_active": d.is_active,
        }
        for d in rows
    ]


@router.post("/drivers", status_code=status.HTTP_201_CREATED)
def create_driver(
    payload: DriverCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    drv = Driver(
        organization_id=ctx.organization.id,
        transporter_id=payload.transporter_id,
        full_name=payload.full_name.strip(),
        license_no=payload.license_no,
        phone=payload.phone,
    )
    db.add(drv)
    record_audit_event(
        db,
        action="driver.created",
        entity_type="driver",
        entity_id=drv.full_name,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(drv)
    return drv


@router.get("/shipments/{shipment_id}/legs")
def list_transport_legs(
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
        db.query(TransportLeg)
        .filter(
            TransportLeg.shipment_id == shipment_id,
            TransportLeg.organization_id == ctx.organization.id,
        )
        .order_by(TransportLeg.sequence_no.asc())
        .all()
    )


@router.post("/shipments/{shipment_id}/legs", status_code=status.HTTP_201_CREATED)
def create_transport_leg(
    shipment_id: str,
    payload: TransportLegCreate,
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

    leg = TransportLeg(
        organization_id=ctx.organization.id,
        shipment_id=sh.id,
        sequence_no=payload.sequence_no,
        mode=payload.mode,
        transporter_id=payload.transporter_id,
        vehicle_id=payload.vehicle_id,
        driver_id=payload.driver_id,
        origin_name=payload.origin_name.strip(),
        destination_name=payload.destination_name.strip(),
        planned_departure=payload.planned_departure,
        planned_eta=payload.planned_eta,
        predicted_eta=payload.planned_eta,
        distance_km=payload.distance_km,
        status="planned",
    )
    db.add(leg)
    db.commit()
    db.refresh(leg)
    return leg


@router.get("/subcontracts")
def list_subcontracts(
    shipment_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == ctx.organization.id).all()
    }
    shipments = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    q = db.query(SubcontractAssignment).filter(
        SubcontractAssignment.organization_id == ctx.organization.id
    )
    if shipment_id:
        q = q.filter(SubcontractAssignment.shipment_id == shipment_id)
    rows = q.order_by(SubcontractAssignment.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "shipment_id": r.shipment_id,
            "shipment_reference": shipments.get(r.shipment_id, r.shipment_id[:8]),
            "primary_transporter_id": r.primary_transporter_id,
            "primary_transporter_name": transporters.get(r.primary_transporter_id, "Unknown"),
            "subcontracted_transporter_id": r.subcontracted_transporter_id,
            "subcontracted_transporter_name": transporters.get(
                r.subcontracted_transporter_id, "Unknown"
            ),
            "approval_status": r.approval_status,
            "unauthorized_flag": r.unauthorized_flag,
            "notes": r.notes,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/subcontracts", status_code=status.HTTP_201_CREATED)
def create_subcontract(
    payload: SubcontractCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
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

    sub = SubcontractAssignment(
        organization_id=ctx.organization.id,
        shipment_id=sh.id,
        leg_id=payload.leg_id,
        primary_transporter_id=payload.primary_transporter_id,
        subcontracted_transporter_id=payload.subcontracted_transporter_id,
        vehicle_id=payload.vehicle_id,
        driver_id=payload.driver_id,
        approval_status="pending",
        unauthorized_flag=True,
        notes=payload.notes,
    )
    db.add(sub)
    record_audit_event(
        db,
        action="subcontract.recorded",
        entity_type="subcontract_assignment",
        entity_id=sh.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"unauthorized_flag": True},
    )
    db.commit()
    db.refresh(sub)
    return sub


@router.patch("/subcontracts/{subcontract_id}/approve")
def approve_subcontract(
    subcontract_id: str,
    payload: SubcontractApprovePayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    sub = (
        db.query(SubcontractAssignment)
        .filter(
            SubcontractAssignment.id == subcontract_id,
            SubcontractAssignment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not sub:
        raise HTTPException(status_code=404, detail="Subcontract record not found.")

    sub.approval_status = payload.approval_status
    sub.approved_by_id = ctx.user.id
    sub.unauthorized_flag = payload.approval_status != "approved"
    if payload.notes:
        sub.notes = payload.notes

    record_audit_event(
        db,
        action="subcontract.reviewed",
        entity_type="subcontract_assignment",
        entity_id=sub.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"approval_status": sub.approval_status},
    )
    db.commit()
    db.refresh(sub)
    return sub

