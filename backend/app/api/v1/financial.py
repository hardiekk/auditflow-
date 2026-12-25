from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.financial import (
    ExpenseTransaction,
    FreightInvoice,
    FreightRateCard,
    ShipmentFinancialClosure,
)
from app.models.operations import Transporter
from app.models.shipment import Shipment
from app.services.audit import record_audit_event
from app.services.financial_service import (
    audit_freight_invoice,
    build_financial_overview,
    close_shipment_financially,
    evaluate_expense_leakage,
    sync_shipment_closure_totals,
)

router = APIRouter(tags=["Financial Intelligence"])


class RateCardCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=60)
    transporter_id: str | None = None
    origin_region: str | None = None
    destination_region: str | None = None
    transport_mode: str = "road"
    vehicle_type: str | None = None
    currency: str = "USD"
    base_rate: float = 0.0
    rate_per_km: float = 0.0
    rate_per_kg: float = 0.0
    rate_per_cbm: float = 0.0
    fuel_surcharge_pct: float = 0.0
    toll_allowance: float = 0.0
    waiting_charge_per_hour: float = 0.0
    loading_unloading_charge: float = 0.0
    valid_from: date | None = None
    valid_to: date | None = None


class FreightInvoiceCreate(BaseModel):
    shipment_id: str
    transporter_id: str | None = None
    rate_card_id: str | None = None
    document_id: str | None = None
    invoice_number: str = Field(min_length=2, max_length=120)
    invoice_date: date | None = None
    currency: str = "USD"
    base_freight_amount: float = 0.0
    fuel_surcharge_amount: float = 0.0
    toll_amount: float = 0.0
    waiting_charge_amount: float = 0.0
    loading_charge_amount: float = 0.0
    other_charges_amount: float = 0.0
    tax_amount: float = 0.0
    total_billed_amount: float = Field(ge=0.0)
    expected_amount: float | None = None
    line_items_json: list[dict] | None = None


class InvoiceDecisionPayload(BaseModel):
    reason: str | None = None


class ExpenseCreate(BaseModel):
    shipment_id: str
    transporter_id: str | None = None
    category: str = Field(
        pattern="^(fuel|toll|parking|detention|demurrage|loading_unloading|waiting|misc)$"
    )
    description: str = Field(min_length=2, max_length=240)
    currency: str = "USD"
    expected_amount: float = 0.0
    actual_amount: float = Field(ge=0.0)
    evidence_note: str | None = None


class ExpenseDecisionPayload(BaseModel):
    status: str = Field(pattern="^(approved|disputed|rejected)$")
    reason: str | None = None


class ClosureUpdatePayload(BaseModel):
    customer_invoice_number: str | None = None
    customer_billed_amount: float | None = None
    customer_paid_amount: float | None = None
    transporter_paid_amount: float | None = None
    delivery_confirmed: bool | None = None
    pod_received: bool | None = None
    customer_invoiced: bool | None = None
    payment_settled: bool | None = None
    notes: str | None = None


class ClosureClosePayload(BaseModel):
    notes: str | None = None


@router.get("/financial/overview")
def get_financial_overview(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return build_financial_overview(db, ctx.organization.id)


@router.get("/freight/rate-cards")
def list_rate_cards(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(FreightRateCard)
        .filter(FreightRateCard.organization_id == ctx.organization.id)
        .order_by(FreightRateCard.created_at.desc())
        .all()
    )
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": r.id,
            "name": r.name,
            "code": r.code,
            "transporter_id": r.transporter_id,
            "transporter_name": transporters.get(r.transporter_id or ""),
            "origin_region": r.origin_region,
            "destination_region": r.destination_region,
            "transport_mode": r.transport_mode,
            "vehicle_type": r.vehicle_type,
            "currency": r.currency,
            "base_rate": r.base_rate,
            "rate_per_km": r.rate_per_km,
            "rate_per_kg": r.rate_per_kg,
            "rate_per_cbm": r.rate_per_cbm,
            "fuel_surcharge_pct": r.fuel_surcharge_pct,
            "toll_allowance": r.toll_allowance,
            "waiting_charge_per_hour": r.waiting_charge_per_hour,
            "loading_unloading_charge": r.loading_unloading_charge,
            "valid_from": r.valid_from,
            "valid_to": r.valid_to,
            "version_no": r.version_no,
            "approval_status": r.approval_status,
            "is_active": r.is_active,
        }
        for r in rows
    ]


@router.post("/freight/rate-cards", status_code=201)
def create_rate_card(
    payload: RateCardCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    latest = (
        db.query(FreightRateCard)
        .filter(
            FreightRateCard.organization_id == ctx.organization.id,
            FreightRateCard.code == payload.code.strip().upper(),
        )
        .order_by(FreightRateCard.version_no.desc())
        .first()
    )
    version_no = (latest.version_no + 1) if latest else 1
    rc = FreightRateCard(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        transporter_id=payload.transporter_id,
        origin_region=payload.origin_region,
        destination_region=payload.destination_region,
        transport_mode=payload.transport_mode,
        vehicle_type=payload.vehicle_type,
        currency=payload.currency.upper(),
        base_rate=payload.base_rate,
        rate_per_km=payload.rate_per_km,
        rate_per_kg=payload.rate_per_kg,
        rate_per_cbm=payload.rate_per_cbm,
        fuel_surcharge_pct=payload.fuel_surcharge_pct,
        toll_allowance=payload.toll_allowance,
        waiting_charge_per_hour=payload.waiting_charge_per_hour,
        loading_unloading_charge=payload.loading_unloading_charge,
        valid_from=payload.valid_from,
        valid_to=payload.valid_to,
        version_no=version_no,
        approval_status="pending",
    )
    db.add(rc)
    db.flush()
    record_audit_event(
        db,
        action="rate_card.created",
        entity_type="freight_rate_card",
        entity_id=rc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"code": rc.code, "version_no": rc.version_no},
    )
    db.commit()
    db.refresh(rc)
    return rc


@router.post("/freight/rate-cards/{rate_card_id}/approve")
def approve_rate_card(
    rate_card_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    rc = (
        db.query(FreightRateCard)
        .filter(
            FreightRateCard.id == rate_card_id,
            FreightRateCard.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not rc:
        raise HTTPException(status_code=404, detail="Rate card not found.")
    rc.approval_status = "approved"
    rc.approved_by_id = ctx.user.id
    record_audit_event(
        db,
        action="rate_card.approved",
        entity_type="freight_rate_card",
        entity_id=rc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    return {"id": rc.id, "approval_status": rc.approval_status}


@router.get("/freight/invoices")
def list_freight_invoices(
    shipment_id: str | None = None,
    audit_status: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(FreightInvoice).filter(FreightInvoice.organization_id == ctx.organization.id)
    if shipment_id:
        q = q.filter(FreightInvoice.shipment_id == shipment_id)
    if audit_status:
        q = q.filter(FreightInvoice.audit_status == audit_status)
    rows = q.order_by(FreightInvoice.created_at.desc()).all()

    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": i.id,
            "shipment_id": i.shipment_id,
            "shipment_reference": ships.get(i.shipment_id, i.shipment_id[:8]),
            "transporter_id": i.transporter_id,
            "transporter_name": transporters.get(i.transporter_id or ""),
            "rate_card_id": i.rate_card_id,
            "invoice_number": i.invoice_number,
            "invoice_date": i.invoice_date,
            "currency": i.currency,
            "base_freight_amount": i.base_freight_amount,
            "fuel_surcharge_amount": i.fuel_surcharge_amount,
            "toll_amount": i.toll_amount,
            "waiting_charge_amount": i.waiting_charge_amount,
            "loading_charge_amount": i.loading_charge_amount,
            "other_charges_amount": i.other_charges_amount,
            "tax_amount": i.tax_amount,
            "total_billed_amount": i.total_billed_amount,
            "expected_amount": i.expected_amount,
            "variance_amount": i.variance_amount,
            "audit_status": i.audit_status,
            "duplicate_of_invoice_id": i.duplicate_of_invoice_id,
            "findings": i.findings_json or [],
            "dispute_reason": i.dispute_reason,
            "created_at": i.created_at,
        }
        for i in rows
    ]


@router.post("/freight/invoices", status_code=201)
def create_and_audit_freight_invoice(
    payload: FreightInvoiceCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(
            Shipment.id == payload.shipment_id,
            Shipment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")

    inv = FreightInvoice(
        organization_id=ctx.organization.id,
        shipment_id=shipment.id,
        transporter_id=payload.transporter_id or shipment.transporter_id,
        rate_card_id=payload.rate_card_id,
        document_id=payload.document_id,
        invoice_number=payload.invoice_number.strip(),
        invoice_date=payload.invoice_date,
        currency=payload.currency.upper(),
        base_freight_amount=payload.base_freight_amount,
        fuel_surcharge_amount=payload.fuel_surcharge_amount,
        toll_amount=payload.toll_amount,
        waiting_charge_amount=payload.waiting_charge_amount,
        loading_charge_amount=payload.loading_charge_amount,
        other_charges_amount=payload.other_charges_amount,
        tax_amount=payload.tax_amount,
        total_billed_amount=payload.total_billed_amount,
        expected_amount=payload.expected_amount or 0.0,
        line_items_json=payload.line_items_json,
    )
    db.add(inv)
    db.flush()
    audit_freight_invoice(db, org_id=ctx.organization.id, invoice=inv, user_id=ctx.user.id)
    db.commit()
    db.refresh(inv)
    return inv


@router.post("/freight/invoices/{invoice_id}/audit")
def rerun_freight_invoice_audit(
    invoice_id: str,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER, RoleName.TRADE_OPERATOR)
    ),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(FreightInvoice)
        .filter(FreightInvoice.id == invoice_id, FreightInvoice.organization_id == ctx.organization.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Freight invoice not found.")
    audit_freight_invoice(db, org_id=ctx.organization.id, invoice=inv, user_id=ctx.user.id)
    db.commit()
    db.refresh(inv)
    return inv


@router.post("/freight/invoices/{invoice_id}/dispute")
def dispute_freight_invoice(
    invoice_id: str,
    payload: InvoiceDecisionPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(FreightInvoice)
        .filter(FreightInvoice.id == invoice_id, FreightInvoice.organization_id == ctx.organization.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Freight invoice not found.")
    inv.audit_status = "disputed"
    inv.dispute_reason = payload.reason or "Flagged for carrier rate dispute."
    inv.resolved_by_id = ctx.user.id
    sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=inv.shipment_id)
    record_audit_event(
        db,
        action="freight_invoice.disputed",
        entity_type="freight_invoice",
        entity_id=inv.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"reason": inv.dispute_reason},
    )
    db.commit()
    return {"id": inv.id, "audit_status": inv.audit_status}


@router.post("/freight/invoices/{invoice_id}/approve")
def approve_freight_invoice(
    invoice_id: str,
    payload: InvoiceDecisionPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    inv = (
        db.query(FreightInvoice)
        .filter(FreightInvoice.id == invoice_id, FreightInvoice.organization_id == ctx.organization.id)
        .first()
    )
    if not inv:
        raise HTTPException(status_code=404, detail="Freight invoice not found.")
    if inv.audit_status == "duplicate_suspect":
        raise HTTPException(
            status_code=400, detail="Duplicate invoices cannot be approved without resolving duplication."
        )
    inv.audit_status = "approved"
    inv.resolved_by_id = ctx.user.id
    if payload.reason:
        inv.dispute_reason = payload.reason
    sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=inv.shipment_id)
    record_audit_event(
        db,
        action="freight_invoice.approved",
        entity_type="freight_invoice",
        entity_id=inv.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"total_billed_amount": inv.total_billed_amount},
    )
    db.commit()
    return {"id": inv.id, "audit_status": inv.audit_status}


@router.get("/freight/expenses")
def list_expenses(
    shipment_id: str | None = None,
    leakage_only: bool = Query(False),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(ExpenseTransaction).filter(ExpenseTransaction.organization_id == ctx.organization.id)
    if shipment_id:
        q = q.filter(ExpenseTransaction.shipment_id == shipment_id)
    if leakage_only:
        q = q.filter(ExpenseTransaction.leakage_flag.is_(True))
    rows = q.order_by(ExpenseTransaction.created_at.desc()).all()
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": e.id,
            "shipment_id": e.shipment_id,
            "shipment_reference": ships.get(e.shipment_id, e.shipment_id[:8]),
            "category": e.category,
            "description": e.description,
            "currency": e.currency,
            "expected_amount": e.expected_amount,
            "actual_amount": e.actual_amount,
            "variance_amount": e.variance_amount,
            "leakage_flag": e.leakage_flag,
            "leakage_reason": e.leakage_reason,
            "status": e.status,
            "evidence_note": e.evidence_note,
            "created_at": e.created_at,
        }
        for e in rows
    ]


@router.post("/freight/expenses", status_code=201)
def create_expense(
    payload: ExpenseCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(
            Shipment.id == payload.shipment_id,
            Shipment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")

    exp = ExpenseTransaction(
        organization_id=ctx.organization.id,
        shipment_id=shipment.id,
        transporter_id=payload.transporter_id or shipment.transporter_id,
        category=payload.category,
        description=payload.description.strip(),
        currency=payload.currency.upper(),
        expected_amount=payload.expected_amount,
        actual_amount=payload.actual_amount,
        evidence_note=payload.evidence_note,
        recorded_by_id=ctx.user.id,
    )
    db.add(exp)
    db.flush()
    evaluate_expense_leakage(db, org_id=ctx.organization.id, expense=exp)
    sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=shipment.id)
    record_audit_event(
        db,
        action="expense.recorded",
        entity_type="expense_transaction",
        entity_id=exp.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={
            "category": exp.category,
            "actual_amount": exp.actual_amount,
            "leakage_flag": exp.leakage_flag,
        },
    )
    db.commit()
    db.refresh(exp)
    return exp


@router.post("/freight/expenses/{expense_id}/decision")
def decide_expense(
    expense_id: str,
    payload: ExpenseDecisionPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    exp = (
        db.query(ExpenseTransaction)
        .filter(
            ExpenseTransaction.id == expense_id,
            ExpenseTransaction.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not exp:
        raise HTTPException(status_code=404, detail="Expense transaction not found.")
    exp.status = payload.status
    exp.approved_by_id = ctx.user.id
    if payload.status == "approved":
        exp.leakage_flag = False
    if payload.reason:
        exp.leakage_reason = payload.reason
    sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=exp.shipment_id)
    record_audit_event(
        db,
        action=f"expense.{payload.status}",
        entity_type="expense_transaction",
        entity_id=exp.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    return {"id": exp.id, "status": exp.status}


@router.get("/financial-closure")
def list_financial_closures(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == ctx.organization.id, Shipment.is_archived.is_(False))
        .order_by(Shipment.created_at.desc())
        .all()
    )
    closures = {
        c.shipment_id: c
        for c in db.query(ShipmentFinancialClosure)
        .filter(ShipmentFinancialClosure.organization_id == ctx.organization.id)
        .all()
    }
    items = []
    for s in shipments:
        c = closures.get(s.id)
        items.append(
            {
                "shipment_id": s.id,
                "shipment_reference": s.reference_number,
                "customer_name": s.customer_name or s.importer_name,
                "operational_status": s.operational_status,
                "currency": c.currency if c else s.currency,
                "customer_invoice_number": c.customer_invoice_number if c else None,
                "customer_billed_amount": c.customer_billed_amount if c else 0.0,
                "customer_paid_amount": c.customer_paid_amount if c else 0.0,
                "transporter_payable_amount": c.transporter_payable_amount if c else 0.0,
                "transporter_paid_amount": c.transporter_paid_amount if c else 0.0,
                "total_expenses_amount": c.total_expenses_amount if c else 0.0,
                "net_margin_amount": c.net_margin_amount if c else 0.0,
                "delivery_confirmed": c.delivery_confirmed if c else False,
                "pod_received": c.pod_received if c else False,
                "freight_reconciled": c.freight_reconciled if c else False,
                "customer_invoiced": c.customer_invoiced if c else False,
                "payment_settled": c.payment_settled if c else False,
                "closure_status": c.closure_status if c else "open",
                "closed_at": c.closed_at if c else None,
            }
        )
    return items


@router.get("/shipments/{shipment_id}/financial-closure")
def get_shipment_financial_closure(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    closure = sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=shipment_id)
    db.commit()
    db.refresh(closure)
    return closure


@router.put("/shipments/{shipment_id}/financial-closure")
def update_shipment_financial_closure(
    shipment_id: str,
    payload: ClosureUpdatePayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    closure = sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=shipment_id)
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(closure, field, val)
    sync_shipment_closure_totals(db, org_id=ctx.organization.id, shipment_id=shipment_id)
    record_audit_event(
        db,
        action="shipment_closure.updated",
        entity_type="shipment_financial_closure",
        entity_id=closure.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(closure)
    return closure


@router.post("/shipments/{shipment_id}/financial-closure/close")
def close_financial_shipment(
    shipment_id: str,
    payload: ClosureClosePayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    try:
        closure = close_shipment_financially(
            db,
            org_id=ctx.organization.id,
            shipment_id=shipment_id,
            user_id=ctx.user.id,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(closure)
    return closure

