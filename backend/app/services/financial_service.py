from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.document import Document, DocumentType
from app.models.financial import (
    ExpenseTransaction,
    FreightInvoice,
    FreightRateCard,
    ShipmentFinancialClosure,
)
from app.models.fleet_routing import DockSession, Route
from app.models.operations import OperationalStatus
from app.models.shipment import Shipment
from app.services.audit import record_audit_event


def compute_expected_freight_from_rate_card(
    db: Session,
    *,
    org_id: str,
    shipment: Shipment,
    rate_card: FreightRateCard | None,
) -> tuple[float, dict[str, Any]]:
    """Deterministically calculate expected freight from rate card, route distance, weight, and dock hours."""
    if rate_card is None:
        return 0.0, {"reason": "No rate card linked"}

    route = (
        db.query(Route)
        .filter(
            Route.organization_id == org_id,
            Route.shipment_id == shipment.id,
            Route.is_active.is_(True),
        )
        .order_by(Route.created_at.desc())
        .first()
    )
    distance_km = float(route.total_distance_km) if route else 0.0
    weight_kg = float(shipment.gross_weight_kg) if shipment.gross_weight_kg is not None else 0.0

    dock_sessions = (
        db.query(DockSession)
        .filter(DockSession.organization_id == org_id, DockSession.shipment_id == shipment.id)
        .all()
    )
    waiting_hours = sum(max(0.0, float(d.waiting_minutes) - 60.0) / 60.0 for d in dock_sessions)

    base_component = float(rate_card.base_rate)
    distance_component = distance_km * float(rate_card.rate_per_km)
    weight_component = weight_kg * float(rate_card.rate_per_kg)
    subtotal_base = base_component + distance_component + weight_component
    fuel_component = subtotal_base * (float(rate_card.fuel_surcharge_pct) / 100.0)
    toll_component = float(rate_card.toll_allowance)
    waiting_component = round(waiting_hours * float(rate_card.waiting_charge_per_hour), 2)
    loading_component = float(rate_card.loading_unloading_charge)

    expected_total = round(
        subtotal_base
        + fuel_component
        + toll_component
        + waiting_component
        + loading_component,
        2,
    )
    breakdown = {
        "rate_card_code": rate_card.code,
        "distance_km": round(distance_km, 2),
        "weight_kg": round(weight_kg, 2),
        "billable_waiting_hours": round(waiting_hours, 2),
        "base_plus_distance_weight": round(subtotal_base, 2),
        "expected_fuel": round(fuel_component, 2),
        "expected_toll": round(toll_component, 2),
        "expected_waiting": waiting_component,
        "expected_loading": round(loading_component, 2),
    }
    return expected_total, breakdown


def audit_freight_invoice(
    db: Session,
    *,
    org_id: str,
    invoice: FreightInvoice,
    user_id: str | None = None,
) -> FreightInvoice:
    """Run deterministic freight invoice audit: duplicate check, rate reconciliation & surcharge anomalies."""
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == invoice.shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    rate_card = None
    if invoice.rate_card_id:
        rate_card = (
            db.query(FreightRateCard)
            .filter(
                FreightRateCard.id == invoice.rate_card_id,
                FreightRateCard.organization_id == org_id,
            )
            .first()
        )
    elif shipment and shipment.transporter_id:
        rate_card = (
            db.query(FreightRateCard)
            .filter(
                FreightRateCard.organization_id == org_id,
                FreightRateCard.transporter_id == shipment.transporter_id,
                FreightRateCard.is_active.is_(True),
            )
            .order_by(FreightRateCard.version_no.desc())
            .first()
        )
        if rate_card:
            invoice.rate_card_id = rate_card.id

    findings: list[dict[str, Any]] = []

    # 1. Duplicate invoice number detection within org
    dup = (
        db.query(FreightInvoice)
        .filter(
            FreightInvoice.organization_id == org_id,
            FreightInvoice.invoice_number == invoice.invoice_number,
            FreightInvoice.id != invoice.id,
        )
        .first()
    )
    if dup:
        invoice.duplicate_of_invoice_id = dup.id
        findings.append(
            {
                "code": "FA-DUP",
                "severity": "critical",
                "title": "Duplicate freight invoice number detected",
                "expected": "Unique invoice number",
                "observed": f"Matches invoice {dup.invoice_number} (ID {dup.id[:8]})",
                "evidence": f"Existing invoice on shipment {dup.shipment_id[:8]} billed {dup.total_billed_amount}",
                "recommended_action": "Hold payment and confirm with transporter accounts before settlement.",
            }
        )

    # 2. Rate card comparison
    if shipment and rate_card:
        expected_total, breakdown = compute_expected_freight_from_rate_card(
            db, org_id=org_id, shipment=shipment, rate_card=rate_card
        )
        invoice.expected_amount = expected_total
        variance = round(float(invoice.total_billed_amount) - expected_total, 2)
        invoice.variance_amount = variance

        if variance > 1.0:
            findings.append(
                {
                    "code": "FA-OVERBILL",
                    "severity": "high" if variance > max(25.0, expected_total * 0.1) else "medium",
                    "title": f"Freight overbilling of {invoice.currency} {variance:.2f} above contracted rate",
                    "expected": f"{invoice.currency} {expected_total:.2f} ({rate_card.code})",
                    "observed": f"{invoice.currency} {invoice.total_billed_amount:.2f}",
                    "evidence": f"Contract breakdown: {breakdown}",
                    "recommended_action": "Dispute variance with carrier or verify approved accessorial charges.",
                }
            )
        if invoice.fuel_surcharge_amount > breakdown["expected_fuel"] + 1.0:
            findings.append(
                {
                    "code": "FA-FUEL",
                    "severity": "medium",
                    "title": "Fuel surcharge exceeds rate card percentage",
                    "expected": f"{invoice.currency} {breakdown['expected_fuel']:.2f}",
                    "observed": f"{invoice.currency} {invoice.fuel_surcharge_amount:.2f}",
                    "evidence": f"Contract fuel surcharge is {rate_card.fuel_surcharge_pct}%",
                    "recommended_action": "Request updated fuel index calculation from transporter.",
                }
            )
        if invoice.toll_amount > breakdown["expected_toll"] + 1.0:
            findings.append(
                {
                    "code": "FA-TOLL",
                    "severity": "low",
                    "title": "Toll charges exceed contracted toll allowance",
                    "expected": f"{invoice.currency} {breakdown['expected_toll']:.2f}",
                    "observed": f"{invoice.currency} {invoice.toll_amount:.2f}",
                    "evidence": "Toll exceeds route allowance",
                    "recommended_action": "Verify highway toll receipts before approval.",
                }
            )
    else:
        invoice.expected_amount = float(invoice.expected_amount or invoice.total_billed_amount)
        invoice.variance_amount = round(
            float(invoice.total_billed_amount) - float(invoice.expected_amount), 2
        )

    # 3. Check if supporting freight invoice document exists on shipment
    has_freight_doc = (
        db.query(Document)
        .filter(
            Document.organization_id == org_id,
            Document.shipment_id == invoice.shipment_id,
            Document.document_type.in_(
                [DocumentType.FREIGHT_INVOICE.value, DocumentType.TRANSPORT_RECEIPT.value, DocumentType.LORRY_RECEIPT.value]
            ),
        )
        .first()
    )
    if not has_freight_doc and not invoice.document_id:
        findings.append(
            {
                "code": "FA-NODOC",
                "severity": "medium",
                "title": "No supporting freight invoice / transport receipt document attached",
                "expected": "Uploaded freight_invoice or transport_receipt",
                "observed": "Missing supporting PDF/image",
                "evidence": f"Shipment {shipment.reference_number if shipment else invoice.shipment_id}",
                "recommended_action": "Upload scanned carrier invoice in Documents tab for evidence linkage.",
            }
        )

    invoice.findings_json = findings
    if dup:
        invoice.audit_status = "duplicate_suspect"
    elif invoice.variance_amount > 1.0:
        invoice.audit_status = "overbilled"
    elif findings:
        invoice.audit_status = "needs_review"
    else:
        invoice.audit_status = "matched"

    sync_shipment_closure_totals(db, org_id=org_id, shipment_id=invoice.shipment_id)
    if user_id:
        record_audit_event(
            db,
            action="freight_invoice.audited",
            entity_type="freight_invoice",
            entity_id=invoice.id,
            organization_id=org_id,
            user_id=user_id,
            after_state={
                "invoice_number": invoice.invoice_number,
                "audit_status": invoice.audit_status,
                "variance_amount": invoice.variance_amount,
            },
        )
    return invoice


def sync_shipment_closure_totals(db: Session, *, org_id: str, shipment_id: str) -> ShipmentFinancialClosure:
    """Recompute AR/AP, expenses, margin, and milestone flags for a shipment without auto-paying."""
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    closure = (
        db.query(ShipmentFinancialClosure)
        .filter(
            ShipmentFinancialClosure.organization_id == org_id,
            ShipmentFinancialClosure.shipment_id == shipment_id,
        )
        .first()
    )
    if closure is None:
        closure = ShipmentFinancialClosure(
            organization_id=org_id,
            shipment_id=shipment_id,
            currency=shipment.currency if shipment else "USD",
        )
        db.add(closure)
        db.flush()

    invoices = (
        db.query(FreightInvoice)
        .filter(FreightInvoice.organization_id == org_id, FreightInvoice.shipment_id == shipment_id)
        .all()
    )
    expenses = (
        db.query(ExpenseTransaction)
        .filter(
            ExpenseTransaction.organization_id == org_id,
            ExpenseTransaction.shipment_id == shipment_id,
            ExpenseTransaction.status != "rejected",
        )
        .all()
    )

    if invoices:
        valid_invoices = [inv for inv in invoices if inv.audit_status != "duplicate_suspect"]
        closure.transporter_payable_amount = round(
            sum(float(inv.total_billed_amount) for inv in valid_invoices), 2
        )
        closure.freight_reconciled = all(
            inv.audit_status in {"matched", "approved"} for inv in valid_invoices
        ) and len(valid_invoices) > 0

    closure.total_expenses_amount = round(sum(float(e.actual_amount) for e in expenses), 2)
    closure.net_margin_amount = round(
        float(closure.customer_billed_amount)
        - float(closure.transporter_payable_amount)
        - float(closure.total_expenses_amount),
        2,
    )

    if shipment:
        if shipment.operational_status in {
            OperationalStatus.DELIVERED.value,
            OperationalStatus.CLOSED.value,
        } or shipment.actual_delivery_date is not None:
            closure.delivery_confirmed = True

    if closure.closure_status != "closed":
        has_dispute = any(inv.audit_status in {"disputed", "overbilled", "duplicate_suspect"} for inv in invoices)
        if has_dispute:
            closure.closure_status = "disputed"
        elif (
            closure.delivery_confirmed
            and closure.pod_received
            and closure.freight_reconciled
            and closure.payment_settled
        ):
            closure.closure_status = "ready_to_close"
        elif invoices or expenses or closure.customer_invoiced:
            closure.closure_status = "in_reconciliation"
        else:
            closure.closure_status = "open"

    return closure


def evaluate_expense_leakage(
    db: Session,
    *,
    org_id: str,
    expense: ExpenseTransaction,
) -> ExpenseTransaction:
    """Detect duplicate expenses, unexpected variances, and excessive surcharges."""
    variance = round(float(expense.actual_amount) - float(expense.expected_amount), 2)
    expense.variance_amount = variance
    reasons: list[str] = []

    dup = (
        db.query(ExpenseTransaction)
        .filter(
            ExpenseTransaction.organization_id == org_id,
            ExpenseTransaction.shipment_id == expense.shipment_id,
            ExpenseTransaction.category == expense.category,
            ExpenseTransaction.actual_amount == expense.actual_amount,
            ExpenseTransaction.id != expense.id,
        )
        .first()
    )
    if dup:
        reasons.append(f"Duplicate {expense.category} charge matching expense {dup.id[:8]}")

    if expense.expected_amount > 0 and variance > max(10.0, expense.expected_amount * 0.15):
        reasons.append(
            f"Actual expense ({expense.actual_amount:.2f}) exceeds expected ({expense.expected_amount:.2f}) by >15%"
        )
    elif expense.expected_amount == 0 and expense.category in {"detention", "demurrage", "misc"} and expense.actual_amount > 50.0:
        reasons.append(f"Unbudgeted {expense.category} charge of {expense.actual_amount:.2f} requires approval")

    if reasons:
        expense.leakage_flag = True
        expense.leakage_reason = "; ".join(reasons)
        expense.status = "flagged"
    else:
        expense.leakage_flag = False
        expense.leakage_reason = None
        if expense.status == "flagged":
            expense.status = "recorded"
    return expense


def build_financial_overview(db: Session, org_id: str) -> dict[str, Any]:
    invoices = db.query(FreightInvoice).filter(FreightInvoice.organization_id == org_id).all()
    expenses = db.query(ExpenseTransaction).filter(ExpenseTransaction.organization_id == org_id).all()
    closures = db.query(ShipmentFinancialClosure).filter(ShipmentFinancialClosure.organization_id == org_id).all()
    rate_cards = db.query(FreightRateCard).filter(FreightRateCard.organization_id == org_id, FreightRateCard.is_active.is_(True)).all()

    total_billed = round(sum(float(i.total_billed_amount) for i in invoices), 2)
    total_expected = round(sum(float(i.expected_amount) for i in invoices), 2)
    potential_overcharge = round(sum(max(0.0, float(i.variance_amount)) for i in invoices), 2)
    flagged_expenses = [e for e in expenses if e.leakage_flag]
    leakage_amount = round(sum(max(0.0, float(e.variance_amount or e.actual_amount)) for e in flagged_expenses), 2)
    discrepancy_count = sum(
        1 for i in invoices if i.audit_status in {"overbilled", "duplicate_suspect", "disputed", "needs_review"}
    ) + len(flagged_expenses)

    return {
        "active_rate_cards": len(rate_cards),
        "total_freight_invoices": len(invoices),
        "total_freight_billed": total_billed,
        "total_freight_expected": total_expected,
        "potential_overcharge": potential_overcharge,
        "flagged_expenses_count": len(flagged_expenses),
        "expense_leakage_amount": leakage_amount,
        "financial_discrepancies_count": discrepancy_count,
        "closures_total": len(closures),
        "closures_completed": sum(1 for c in closures if c.closure_status == "closed"),
        "total_ar_billed": round(sum(float(c.customer_billed_amount) for c in closures), 2),
        "total_ar_collected": round(sum(float(c.customer_paid_amount) for c in closures), 2),
        "total_ap_payable": round(sum(float(c.transporter_payable_amount) for c in closures), 2),
        "total_ap_paid": round(sum(float(c.transporter_paid_amount) for c in closures), 2),
    }


def close_shipment_financially(
    db: Session,
    *,
    org_id: str,
    shipment_id: str,
    user_id: str,
    notes: str | None = None,
) -> ShipmentFinancialClosure:
    closure = sync_shipment_closure_totals(db, org_id=org_id, shipment_id=shipment_id)
    if closure.closure_status == "disputed":
        raise ValueError("Resolve open freight invoice disputes before closing shipment financially.")
    closure.closure_status = "closed"
    closure.closed_at = datetime.now(UTC)
    closure.closed_by_id = user_id
    if notes:
        closure.notes = notes
    shipment = db.get(Shipment, shipment_id)
    if shipment and shipment.operational_status == OperationalStatus.DELIVERED.value:
        shipment.operational_status = OperationalStatus.CLOSED.value
    record_audit_event(
        db,
        action="shipment_closure.closed",
        entity_type="shipment_financial_closure",
        entity_id=closure.id,
        organization_id=org_id,
        user_id=user_id,
        after_state={
            "shipment_id": shipment_id,
            "net_margin_amount": closure.net_margin_amount,
            "closure_status": "closed",
        },
    )
    return closure

