import json
import random
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.document_ai.providers import get_ai_provider
from app.models.auth import Organization, User
from app.models.financial import ExpenseTransaction, FreightInvoice
from app.models.fleet_routing import SubcontractAssignment
from app.models.intelligence_stage4 import (
    AIAgentRun,
    CargoIncident,
    IoTDevice,
    RiskAssessment,
    TelemetryRecord,
    WorkflowExecution,
    WorkflowRule,
)
from app.models.operations import OperationalStatus, ShipmentEvent
from app.models.shipment import Shipment
from app.models.system import Notification, OrganizationSetting
from app.models.verification import Finding, FindingStatus
from app.services.audit import record_audit_event

RISK_DISCLAIMER = (
    "Internal operational review-priority indicator only; not a legal determination or proof of fraud."
)


def assess_shipment_risk(db: Session, *, org_id: str, shipment: Shipment) -> RiskAssessment:
    """Compute explainable, evidence-backed 6-dimension shipment risk assessment."""
    today = date.today()
    factors: list[dict[str, Any]] = []

    # 1. Delay risk
    delay_score = 0.0
    if shipment.operational_status == OperationalStatus.DELAYED.value:
        delay_score = 75.0
        factors.append(
            {
                "category": "delay",
                "severity": "high",
                "score": 75,
                "evidence": f"Operational status is delayed (ETA {shipment.expected_delivery_date or 'unset'})",
                "recommended_action": "Contact transporter for revised ETA and inspect dock waiting logs.",
            }
        )
    elif (
        shipment.expected_delivery_date
        and shipment.actual_delivery_date is None
        and shipment.expected_delivery_date < today
    ):
        days_late = (today - shipment.expected_delivery_date).days
        delay_score = min(90.0, 45.0 + days_late * 10.0)
        factors.append(
            {
                "category": "delay",
                "severity": "high",
                "score": delay_score,
                "evidence": f"Shipment is {days_late} day(s) past expected delivery date {shipment.expected_delivery_date}",
                "recommended_action": "Confirm delivery milestone or trigger carrier escalation.",
            }
        )

    # 2. Discrepancy & Certificate Expiry (R1-R10 findings)
    open_findings = (
        db.query(Finding)
        .filter(
            Finding.organization_id == org_id,
            Finding.shipment_id == shipment.id,
            Finding.status.in_(
                [FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value]
            ),
        )
        .all()
    )
    discrepancy_score = min(100.0, sum(30.0 if f.severity == "critical" else 18.0 if f.severity == "high" else 10.0 for f in open_findings))
    for f in open_findings[:3]:
        factors.append(
            {
                "category": "certificate" if f.rule_code == "R5" else "discrepancy",
                "severity": f.severity,
                "score": 30 if f.severity == "critical" else 18,
                "evidence": f"{f.rule_code}: {f.title} ({f.expected_value or '—'} vs {f.observed_value or '—'})",
                "recommended_action": f.suggested_action,
            }
        )
    cert_score = min(100.0, sum(40.0 for f in open_findings if f.rule_code == "R5"))

    # 3. Financial leakage / overbilling risk
    invoices = (
        db.query(FreightInvoice)
        .filter(FreightInvoice.organization_id == org_id, FreightInvoice.shipment_id == shipment.id)
        .all()
    )
    expenses = (
        db.query(ExpenseTransaction)
        .filter(ExpenseTransaction.organization_id == org_id, ExpenseTransaction.shipment_id == shipment.id)
        .all()
    )
    fin_issues = [i for i in invoices if i.audit_status in {"overbilled", "duplicate_suspect", "disputed"}]
    leak_exps = [e for e in expenses if e.leakage_flag]
    financial_score = min(100.0, len(fin_issues) * 35.0 + len(leak_exps) * 20.0)
    if fin_issues or leak_exps:
        factors.append(
            {
                "category": "financial",
                "severity": "high" if fin_issues else "medium",
                "score": financial_score,
                "evidence": f"{len(fin_issues)} freight invoice dispute(s) and {len(leak_exps)} flagged expense(s)",
                "recommended_action": "Review Freight Audit and Expense Leakage before approving settlement.",
            }
        )

    # 4. Cargo condition & cold-chain excursions
    open_incidents = (
        db.query(CargoIncident)
        .filter(
            CargoIncident.organization_id == org_id,
            CargoIncident.shipment_id == shipment.id,
            CargoIncident.status != "resolved",
        )
        .all()
    )
    excursions = (
        db.query(TelemetryRecord)
        .filter(
            TelemetryRecord.organization_id == org_id,
            TelemetryRecord.shipment_id == shipment.id,
            TelemetryRecord.excursion_flag.is_(True),
        )
        .count()
    )
    cargo_score = min(100.0, len(open_incidents) * 35.0 + excursions * 20.0)
    if open_incidents or excursions:
        factors.append(
            {
                "category": "cargo_iot",
                "severity": "critical" if excursions else "high",
                "score": cargo_score,
                "evidence": f"{len(open_incidents)} open cargo incident(s), {excursions} telemetry excursion(s)",
                "recommended_action": "Inspect cargo seal/condition report and cold-chain temperature log.",
            }
        )

    # 5. Transporter / Subcontracting risk
    unauth_sub = (
        db.query(SubcontractAssignment)
        .filter(
            SubcontractAssignment.organization_id == org_id,
            SubcontractAssignment.shipment_id == shipment.id,
            SubcontractAssignment.unauthorized_flag.is_(True),
        )
        .count()
    )
    transporter_score = min(100.0, unauth_sub * 40.0)
    if unauth_sub:
        factors.append(
            {
                "category": "transporter",
                "severity": "high",
                "score": transporter_score,
                "evidence": f"{unauth_sub} unapproved subcontract assignment(s) detected",
                "recommended_action": "Verify carrier authorization and secondary driver credentials.",
            }
        )

    weighted = round(
        min(
            100.0,
            delay_score * 0.25
            + discrepancy_score * 0.25
            + financial_score * 0.15
            + cargo_score * 0.20
            + cert_score * 0.05
            + transporter_score * 0.10,
        ),
        1,
    )
    # Keep existing cached score if higher from R1-R10 verification run
    if shipment.risk_score_cached and float(shipment.risk_score_cached) > weighted:
        weighted = round(float(shipment.risk_score_cached), 1)

    band = "critical" if weighted >= 75 else "high" if weighted >= 50 else "medium" if weighted >= 20 else "low"
    shipment.risk_score_cached = weighted

    ra = RiskAssessment(
        organization_id=org_id,
        shipment_id=shipment.id,
        overall_risk_score=weighted,
        risk_band=band,
        delay_risk_score=round(delay_score, 1),
        discrepancy_risk_score=round(discrepancy_score, 1),
        financial_risk_score=round(financial_score, 1),
        cargo_risk_score=round(cargo_score, 1),
        certificate_risk_score=round(cert_score, 1),
        transporter_risk_score=round(transporter_score, 1),
        factors_json=factors,
        disclaimer=RISK_DISCLAIMER,
    )
    db.add(ra)
    return ra


def evaluate_telemetry_record(
    db: Session,
    *,
    org_id: str,
    device: IoTDevice,
    temperature_c: float | None,
    humidity_pct: float | None,
    shock_g: float | None,
    door_open: bool,
    lat: float | None,
    lng: float | None,
    is_simulated: bool,
    user_id: str | None = None,
) -> TelemetryRecord:
    reasons: list[str] = []
    if temperature_c is not None:
        if temperature_c < device.temp_min_c:
            reasons.append(f"Temp {temperature_c}°C below min {device.temp_min_c}°C")
        elif temperature_c > device.temp_max_c:
            reasons.append(f"Temp {temperature_c}°C exceeded max {device.temp_max_c}°C")
    if humidity_pct is not None and humidity_pct > device.humidity_max_pct:
        reasons.append(f"Humidity {humidity_pct}% exceeded max {device.humidity_max_pct}%")
    if shock_g is not None and shock_g > 3.0:
        reasons.append(f"High shock event {shock_g}g detected")
    if door_open:
        reasons.append("Unexpected cargo door open event")

    excursion_flag = len(reasons) > 0
    excursion_reason = "; ".join(reasons) if reasons else None

    rec = TelemetryRecord(
        organization_id=org_id,
        device_id=device.id,
        shipment_id=device.assigned_shipment_id,
        recorded_at=datetime.now(UTC),
        temperature_c=temperature_c,
        humidity_pct=humidity_pct,
        shock_g=shock_g,
        door_open=door_open,
        lat=lat,
        lng=lng,
        is_simulated=is_simulated or device.is_simulated_device,
        excursion_flag=excursion_flag,
        excursion_reason=excursion_reason,
    )
    device.last_seen_at = rec.recorded_at
    db.add(rec)
    db.flush()

    if excursion_flag and device.assigned_shipment_id:
        inc = CargoIncident(
            organization_id=org_id,
            shipment_id=device.assigned_shipment_id,
            incident_type="temperature_excursion",
            severity="high",
            description=(
                f"{'[SIMULATED TELEMETRY] ' if rec.is_simulated else ''}"
                f"Sensor {device.device_uid}: {excursion_reason}"
            ),
            corrective_action="Verify reefer unit setpoint and inspect temperature-sensitive cargo.",
            status="open",
        )
        db.add(inc)
        db.add(
            ShipmentEvent(
                organization_id=org_id,
                shipment_id=device.assigned_shipment_id,
                event_type="cold_chain_excursion",
                title=f"Cold-Chain Excursion ({device.device_uid})",
                description=inc.description,
                source_type="iot_simulator" if rec.is_simulated else "iot_sensor",
                actor_user_id=user_id,
            )
        )
        if user_id:
            db.add(
                Notification(
                    organization_id=org_id,
                    user_id=user_id,
                    title=f"Cold-Chain Alert: {device.device_uid}",
                    message=inc.description,
                    link="/cargo-monitoring",
                )
            )
    return rec


def simulate_cold_chain_reading(device: IoTDevice, trigger_excursion: bool = False) -> dict[str, Any]:
    """Generate explicitly marked simulated telemetry for development/testing when hardware is absent."""
    if trigger_excursion:
        temp = round(device.temp_max_c + random.uniform(2.5, 6.0), 1)
        hum = round(device.humidity_max_pct + 8.0, 1)
    else:
        mid = (device.temp_min_c + device.temp_max_c) / 2.0
        temp = round(mid + random.uniform(-0.8, 0.8), 1)
        hum = round(max(35.0, device.humidity_max_pct - 12.0), 1)
    return {
        "temperature_c": temp,
        "humidity_pct": hum,
        "shock_g": 0.4,
        "door_open": trigger_excursion,
        "is_simulated": True,
    }


def trigger_workflow_rule(
    db: Session,
    *,
    org_id: str,
    rule: WorkflowRule,
    shipment_id: str | None,
    user_id: str,
) -> WorkflowExecution:
    """Evaluate a workflow rule with mandatory human approval gate for consequential actions."""
    proposed = {
        "rule_name": rule.name,
        "action_type": rule.action_type,
        "shipment_id": shipment_id,
        "condition": rule.condition_json,
    }
    exec_row = WorkflowExecution(
        organization_id=org_id,
        workflow_rule_id=rule.id,
        shipment_id=shipment_id,
        trigger_event=rule.trigger_event,
        status="awaiting_approval" if rule.requires_human_approval else "executed",
        proposed_action_json=proposed,
        executed_at=None if rule.requires_human_approval else datetime.now(UTC),
    )
    db.add(exec_row)
    db.flush()

    if not rule.requires_human_approval and rule.action_type == "notify_operator":
        db.add(
            Notification(
                organization_id=org_id,
                user_id=user_id,
                title=f"Workflow Notification: {rule.name}",
                message=f"Automated notification triggered for {rule.trigger_event}.",
                link=f"/shipments/{shipment_id}" if shipment_id else "/workflows",
            )
        )

    record_audit_event(
        db,
        action="workflow.triggered",
        entity_type="workflow_execution",
        entity_id=exec_row.id,
        organization_id=org_id,
        user_id=user_id,
        after_state={"status": exec_row.status, "action_type": rule.action_type},
    )
    return exec_row


def run_controlled_agent(
    db: Session,
    *,
    org: Organization,
    user: User,
    agent_type: str,
    shipment_id: str | None = None,
) -> AIAgentRun:
    """Execute a permission-aware read-only analysis agent that proposes (never auto-commits) high-impact changes."""
    tools_invoked: list[str] = []
    context: dict[str, Any] = {"agent_type": agent_type}

    if shipment_id:
        sh = (
            db.query(Shipment)
            .filter(Shipment.id == shipment_id, Shipment.organization_id == org.id)
            .first()
        )
        if sh:
            tools_invoked.append("read_shipment")
            context["shipment"] = {
                "reference_number": sh.reference_number,
                "operational_status": sh.operational_status,
                "status": sh.status,
                "risk_score_cached": sh.risk_score_cached,
            }
            tools_invoked.append("read_findings")
            findings = (
                db.query(Finding)
                .filter(Finding.organization_id == org.id, Finding.shipment_id == sh.id)
                .all()
            )
            context["open_findings"] = [
                {"rule": f.rule_code, "severity": f.severity, "title": f.title}
                for f in findings
                if f.status != FindingStatus.RESOLVED.value
            ]
            tools_invoked.append("read_financials")
            invs = (
                db.query(FreightInvoice)
                .filter(FreightInvoice.organization_id == org.id, FreightInvoice.shipment_id == sh.id)
                .all()
            )
            context["freight_invoices"] = [
                {"invoice_number": i.invoice_number, "audit_status": i.audit_status, "variance": i.variance_amount}
                for i in invs
            ]
            tools_invoked.append("read_telemetry_and_cargo")
            incidents = (
                db.query(CargoIncident)
                .filter(CargoIncident.organization_id == org.id, CargoIncident.shipment_id == sh.id)
                .all()
            )
            context["cargo_incidents"] = [
                {"type": inc.incident_type, "severity": inc.severity, "status": inc.status}
                for inc in incidents
            ]
    else:
        tools_invoked.append("read_org_queue")
        context["active_shipments_count"] = (
            db.query(Shipment)
            .filter(Shipment.organization_id == org.id, Shipment.is_archived.is_(False))
            .count()
        )
        context["open_findings_count"] = (
            db.query(Finding)
            .filter(Finding.organization_id == org.id, Finding.status == FindingStatus.OPEN.value)
            .count()
        )

    settings = get_settings()
    org_setting = (
        db.query(OrganizationSetting)
        .filter(OrganizationSetting.organization_id == org.id)
        .first()
    )
    configured_provider = (
        org_setting.ai_provider
        if org_setting and org_setting.ai_provider != "none"
        else settings.AI_PROVIDER
    )
    provider = get_ai_provider(configured_provider, authorized=org.ai_processing_authorized)

    token_usage = None
    summary_text = (
        f"Deterministic {agent_type.replace('_', ' ')} scan completed using {', '.join(tools_invoked)}. "
        "Review recommended actions below before human approval."
    )
    if configured_provider == "openrouter" and org.ai_processing_authorized and hasattr(provider, "chat_with_history"):
        res = provider.chat_with_history(
            [
                {
                    "role": "system",
                    "content": (
                        f"You are the AuditFlow AI {agent_type} specialist agent. "
                        "Provide a concise plain-text/Markdown operational assessment grounded ONLY in the context JSON. "
                        "Recommend next actions requiring human approval."
                    ),
                },
                {"role": "user", "content": json.dumps(context, default=str)},
            ],
            temperature=0.2,
            max_tokens=450,
        )
        if res.status == "ok" and res.content:
            summary_text = res.content
            token_usage = res.usage

    recommendations = [
        {
            "action": "Human review required before approving findings or freight payouts",
            "agent_type": agent_type,
            "shipment_id": shipment_id,
        }
    ]
    run = AIAgentRun(
        organization_id=org.id,
        agent_type=agent_type,
        shipment_id=shipment_id,
        status="awaiting_approval",
        summary_text=summary_text,
        recommendations_json=recommendations,
        tools_invoked_json=tools_invoked,
        token_usage_json=token_usage,
        requires_approval=True,
        initiated_by_id=user.id,
    )
    db.add(run)
    db.flush()
    record_audit_event(
        db,
        action="ai_agent.executed",
        entity_type="ai_agent_run",
        entity_id=run.id,
        organization_id=org.id,
        user_id=user.id,
        after_state={"agent_type": agent_type, "tools": tools_invoked},
    )
    return run
