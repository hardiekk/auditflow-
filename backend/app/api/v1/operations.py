from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.document import Document, DocumentVersion
from app.models.operations import (
    CustodyHandover,
    HandoverEvidence,
    OperationalStatus,
    ShipmentEvent,
    Transporter,
)
from app.models.shipment import Shipment
from app.schemas.operations import (
    CustodyHandoverCreate,
    CustodyHandoverResponse,
    HandoverEvidenceCreate,
    HandoverEvidenceResponse,
    ShipmentEventCreate,
    ShipmentEventResponse,
    TransporterCreate,
    TransporterResponse,
)
from app.services.audit import record_audit_event
from app.services.custody_service import count_org_custody_gaps, evaluate_handover_status

router = APIRouter(tags=["Operations & Custody"])


class AcknowledgePayload(BaseModel):
    acknowledgment_type: str = "digital_ack"
    acknowledged_by: str


def _get_org_shipment(db: Session, org_id: str, shipment_id: str) -> Shipment:
    sh = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    if not sh:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
    return sh


@router.get("/transporters", response_model=list[TransporterResponse])
def list_transporters(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(Transporter)
        .filter(Transporter.organization_id == ctx.organization.id)
        .order_by(Transporter.name.asc())
        .all()
    )


@router.post("/transporters", response_model=TransporterResponse, status_code=status.HTTP_201_CREATED)
def create_transporter(
    payload: TransporterCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Transporter)
        .filter(
            Transporter.organization_id == ctx.organization.id,
            Transporter.code == payload.code.strip().upper(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Transporter code already exists.")

    tr = Transporter(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        mode_capabilities=payload.mode_capabilities or ["road"],
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        is_active=True,
    )
    db.add(tr)
    record_audit_event(
        db,
        action="transporter.created",
        entity_type="transporter",
        entity_id=tr.code,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"name": tr.name, "code": tr.code},
    )
    db.commit()
    db.refresh(tr)
    return tr


@router.get("/shipments/{shipment_id}/events", response_model=list[ShipmentEventResponse])
def list_shipment_events(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _get_org_shipment(db, ctx.organization.id, shipment_id)
    return (
        db.query(ShipmentEvent)
        .filter(
            ShipmentEvent.shipment_id == shipment_id,
            ShipmentEvent.organization_id == ctx.organization.id,
        )
        .order_by(ShipmentEvent.occurred_at.desc(), ShipmentEvent.created_at.desc())
        .all()
    )


@router.post(
    "/shipments/{shipment_id}/events",
    response_model=ShipmentEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_shipment_event(
    shipment_id: str,
    payload: ShipmentEventCreate,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    sh = _get_org_shipment(db, ctx.organization.id, shipment_id)

    if payload.idempotency_key:
        dup = (
            db.query(ShipmentEvent)
            .filter(
                ShipmentEvent.organization_id == ctx.organization.id,
                ShipmentEvent.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if dup:
            return dup

    valid_ops = {s.value for s in OperationalStatus}
    op_status = payload.operational_status
    if op_status is not None and op_status not in valid_ops:
        raise HTTPException(status_code=400, detail="Invalid operational_status value.")

    ev = ShipmentEvent(
        organization_id=ctx.organization.id,
        shipment_id=sh.id,
        event_type=payload.event_type.strip(),
        operational_status=op_status,
        title=payload.title.strip(),
        description=payload.description,
        location_name=payload.location_name,
        occurred_at=payload.occurred_at or datetime.now(UTC),
        source_type=payload.source_type,
        idempotency_key=payload.idempotency_key,
        actor_user_id=ctx.user.id,
        metadata_json=payload.metadata_json,
    )
    db.add(ev)

    if op_status:
        sh.operational_status = op_status
        if op_status == OperationalStatus.DELIVERED.value and sh.actual_delivery_date is None:
            sh.actual_delivery_date = (ev.occurred_at).date()

    record_audit_event(
        db,
        action="shipment.event_recorded",
        entity_type="shipment",
        entity_id=sh.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"event_type": ev.event_type, "operational_status": op_status},
    )
    db.commit()
    db.refresh(ev)
    return ev


@router.get("/timeline")
def list_org_timeline(
    shipment_id: str | None = None,
    event_type: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = (
        db.query(ShipmentEvent, Shipment.reference_number)
        .join(Shipment, Shipment.id == ShipmentEvent.shipment_id)
        .filter(ShipmentEvent.organization_id == ctx.organization.id)
    )
    if shipment_id:
        q = q.filter(ShipmentEvent.shipment_id == shipment_id)
    if event_type:
        q = q.filter(ShipmentEvent.event_type == event_type)
    rows = q.order_by(ShipmentEvent.occurred_at.desc()).limit(limit).all()
    return [
        {
            "id": ev.id,
            "shipment_id": ev.shipment_id,
            "shipment_reference": ref,
            "event_type": ev.event_type,
            "operational_status": ev.operational_status,
            "title": ev.title,
            "description": ev.description,
            "location_name": ev.location_name,
            "occurred_at": ev.occurred_at,
            "source_type": ev.source_type,
        }
        for ev, ref in rows
    ]


@router.get("/shipments/{shipment_id}/custody", response_model=list[CustodyHandoverResponse])
def list_shipment_custody(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _get_org_shipment(db, ctx.organization.id, shipment_id)
    return (
        db.query(CustodyHandover)
        .filter(
            CustodyHandover.shipment_id == shipment_id,
            CustodyHandover.organization_id == ctx.organization.id,
        )
        .order_by(CustodyHandover.sequence_no.asc(), CustodyHandover.handed_over_at.asc())
        .all()
    )


@router.post(
    "/shipments/{shipment_id}/custody",
    response_model=CustodyHandoverResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_custody_handover(
    shipment_id: str,
    payload: CustodyHandoverCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    sh = _get_org_shipment(db, ctx.organization.id, shipment_id)
    next_seq = (
        db.query(CustodyHandover)
        .filter(CustodyHandover.shipment_id == sh.id)
        .count()
        + 1
    )
    discrepancy_flag, ver_status = evaluate_handover_status(
        condition_status=payload.condition_status,
        quantity_expected=payload.quantity_expected,
        quantity_received=payload.quantity_received,
        acknowledgment_type=payload.acknowledgment_type,
        has_evidence=False,
    )

    ho = CustodyHandover(
        organization_id=ctx.organization.id,
        shipment_id=sh.id,
        sequence_no=next_seq,
        sender_name=payload.sender_name.strip(),
        sender_role=payload.sender_role.strip(),
        receiver_name=payload.receiver_name.strip(),
        receiver_role=payload.receiver_role.strip(),
        location_name=payload.location_name.strip(),
        handed_over_at=payload.handed_over_at or datetime.now(UTC),
        condition_status=payload.condition_status,
        quantity_expected=payload.quantity_expected,
        quantity_received=payload.quantity_received,
        unit=payload.unit,
        acknowledgment_type=payload.acknowledgment_type,
        acknowledged_by=payload.acknowledged_by,
        discrepancy_flag=discrepancy_flag,
        discrepancy_notes=payload.discrepancy_notes,
        verification_status=ver_status,
        created_by_id=ctx.user.id,
    )
    db.add(ho)
    db.flush()

    db.add(
        ShipmentEvent(
            organization_id=ctx.organization.id,
            shipment_id=sh.id,
            event_type="custody_handover",
            title=f"Custody #{next_seq}: {ho.sender_name} -> {ho.receiver_name}",
            description=f"Location: {ho.location_name} | Condition: {ho.condition_status}",
            location_name=ho.location_name,
            occurred_at=ho.handed_over_at,
            source_type="manual",
            actor_user_id=ctx.user.id,
        )
    )

    record_audit_event(
        db,
        action="custody.handover_recorded",
        entity_type="custody_handover",
        entity_id=ho.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={
            "shipment_id": sh.id,
            "sequence_no": next_seq,
            "discrepancy_flag": discrepancy_flag,
        },
    )
    db.commit()
    db.refresh(ho)
    return ho


@router.post("/custody/{handover_id}/evidence", response_model=HandoverEvidenceResponse)
def attach_handover_evidence(
    handover_id: str,
    payload: HandoverEvidenceCreate,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    ho = (
        db.query(CustodyHandover)
        .filter(
            CustodyHandover.id == handover_id,
            CustodyHandover.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ho:
        raise HTTPException(status_code=404, detail="Custody handover not found.")

    sha_hex = None
    doc_ver_id = payload.document_version_id
    if payload.document_id:
        doc = (
            db.query(Document)
            .filter(Document.id == payload.document_id, Document.organization_id == ctx.organization.id)
            .first()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Referenced document not found.")
        ver = (
            db.query(DocumentVersion)
            .filter(DocumentVersion.document_id == doc.id, DocumentVersion.is_current.is_(True))
            .first()
        )
        if ver:
            doc_ver_id = ver.id
            sha_hex = ver.sha256_hash

    ev = HandoverEvidence(
        organization_id=ctx.organization.id,
        handover_id=ho.id,
        document_id=payload.document_id,
        document_version_id=doc_ver_id,
        evidence_type=payload.evidence_type,
        sha256_hash=sha_hex,
        notes=payload.notes,
    )
    db.add(ev)
    if not ho.discrepancy_flag and ho.verification_status == "pending_proof":
        ho.verification_status = "verified"

    record_audit_event(
        db,
        action="custody.evidence_attached",
        entity_type="custody_handover",
        entity_id=ho.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"evidence_type": payload.evidence_type, "document_id": payload.document_id},
    )
    db.commit()
    db.refresh(ev)
    return ev


@router.patch("/custody/{handover_id}/acknowledge", response_model=CustodyHandoverResponse)
def acknowledge_custody_handover(
    handover_id: str,
    payload: AcknowledgePayload,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    ho = (
        db.query(CustodyHandover)
        .filter(
            CustodyHandover.id == handover_id,
            CustodyHandover.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ho:
        raise HTTPException(status_code=404, detail="Custody handover not found.")

    ho.acknowledgment_type = payload.acknowledgment_type
    ho.acknowledged_by = payload.acknowledged_by.strip()
    discrepancy, ver_status = evaluate_handover_status(
        condition_status=ho.condition_status,
        quantity_expected=ho.quantity_expected,
        quantity_received=ho.quantity_received,
        acknowledgment_type=ho.acknowledgment_type,
        has_evidence=len(ho.evidence_items) > 0,
    )
    ho.discrepancy_flag = discrepancy
    ho.verification_status = ver_status
    record_audit_event(
        db,
        action="custody.acknowledged",
        entity_type="custody_handover",
        entity_id=ho.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"acknowledged_by": ho.acknowledged_by, "verification_status": ver_status},
    )
    db.commit()
    db.refresh(ho)
    return ho


@router.get("/custody/overview")
def custody_overview(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    handovers = (
        db.query(CustodyHandover, Shipment.reference_number)
        .join(Shipment, Shipment.id == CustodyHandover.shipment_id)
        .filter(CustodyHandover.organization_id == ctx.organization.id)
        .order_by(CustodyHandover.handed_over_at.desc())
        .limit(100)
        .all()
    )
    gap_count, anomalies = count_org_custody_gaps(db, ctx.organization.id)
    return {
        "total_handovers": len(handovers),
        "verified_count": sum(1 for h, _ in handovers if h.verification_status == "verified"),
        "pending_proof_count": sum(
            1 for h, _ in handovers if h.verification_status == "pending_proof"
        ),
        "discrepancy_count": sum(1 for h, _ in handovers if h.discrepancy_flag),
        "anomaly_count": gap_count,
        "anomalies": anomalies,
        "handovers": [
            {
                "id": h.id,
                "shipment_id": h.shipment_id,
                "shipment_reference": ref,
                "sequence_no": h.sequence_no,
                "sender_name": h.sender_name,
                "sender_role": h.sender_role,
                "receiver_name": h.receiver_name,
                "receiver_role": h.receiver_role,
                "location_name": h.location_name,
                "handed_over_at": h.handed_over_at,
                "condition_status": h.condition_status,
                "quantity_expected": float(h.quantity_expected)
                if h.quantity_expected is not None
                else None,
                "quantity_received": float(h.quantity_received)
                if h.quantity_received is not None
                else None,
                "unit": h.unit,
                "acknowledgment_type": h.acknowledgment_type,
                "acknowledged_by": h.acknowledged_by,
                "discrepancy_flag": h.discrepancy_flag,
                "verification_status": h.verification_status,
            }
            for h, ref in handovers
        ],
    }

