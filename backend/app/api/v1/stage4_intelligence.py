from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.intelligence_stage4 import (
    AIAgentRun,
    CargoIncident,
    CargoInspection,
    IoTDevice,
    RiskAssessment,
    TelemetryRecord,
    WorkflowExecution,
    WorkflowRule,
)
from app.models.shipment import Shipment
from app.services.audit import record_audit_event
from app.services.stage4_service import (
    RISK_DISCLAIMER,
    assess_shipment_risk,
    evaluate_telemetry_record,
    run_controlled_agent,
    simulate_cold_chain_reading,
    trigger_workflow_rule,
)

router = APIRouter(tags=["Stage 4 Advanced Intelligence"])


class CargoInspectionCreate(BaseModel):
    shipment_id: str
    inspector_name: str = Field(min_length=2, max_length=160)
    inspection_stage: str = "warehouse_receipt"
    seal_number: str | None = None
    seal_intact: bool = True
    packaging_condition: str = "intact"
    quantity_expected: float | None = None
    quantity_observed: float | None = None
    damage_detected: bool = False
    notes: str | None = None


class IncidentResolvePayload(BaseModel):
    corrective_action: str = Field(min_length=2, max_length=500)


class IoTDeviceCreate(BaseModel):
    device_uid: str = Field(min_length=2, max_length=100)
    device_type: str = "temp_humidity"
    assigned_shipment_id: str | None = None
    temp_min_c: float = 2.0
    temp_max_c: float = 8.0
    humidity_max_pct: float = 75.0
    is_simulated_device: bool = False


class TelemetryIngestPayload(BaseModel):
    device_id: str
    temperature_c: float | None = None
    humidity_pct: float | None = None
    shock_g: float | None = None
    door_open: bool = False
    lat: float | None = None
    lng: float | None = None
    is_simulated: bool = False


class SimulateTelemetryPayload(BaseModel):
    trigger_excursion: bool = False


class WorkflowRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    trigger_event: str = Field(min_length=2, max_length=80)
    condition_json: dict = Field(default_factory=dict)
    action_type: str = Field(min_length=2, max_length=60)
    requires_human_approval: bool = True


class WorkflowTriggerPayload(BaseModel):
    shipment_id: str | None = None


class AgentRunPayload(BaseModel):
    agent_type: str = Field(
        pattern="^(shipment_monitor|delay_investigator|freight_auditor|finding_prioritizer|executive_summarizer)$"
    )
    shipment_id: str | None = None


@router.get("/risk/overview")
def risk_intelligence_overview(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == ctx.organization.id, Shipment.is_archived.is_(False))
        .all()
    )
    assessments = []
    for s in shipments:
        latest = (
            db.query(RiskAssessment)
            .filter(
                RiskAssessment.organization_id == ctx.organization.id,
                RiskAssessment.shipment_id == s.id,
            )
            .order_by(RiskAssessment.created_at.desc())
            .first()
        )
        if not latest:
            latest = assess_shipment_risk(db, org_id=ctx.organization.id, shipment=s)
        assessments.append(
            {
                "shipment_id": s.id,
                "shipment_reference": s.reference_number,
                "customer": s.customer_name or s.importer_name,
                "operational_status": s.operational_status,
                "overall_risk_score": latest.overall_risk_score,
                "risk_band": latest.risk_band,
                "delay_risk_score": latest.delay_risk_score,
                "discrepancy_risk_score": latest.discrepancy_risk_score,
                "financial_risk_score": latest.financial_risk_score,
                "cargo_risk_score": latest.cargo_risk_score,
                "certificate_risk_score": latest.certificate_risk_score,
                "transporter_risk_score": latest.transporter_risk_score,
                "factors": latest.factors_json,
                "assessed_at": latest.created_at,
            }
        )
    db.commit()
    assessments.sort(key=lambda x: x["overall_risk_score"], reverse=True)
    return {
        "disclaimer": RISK_DISCLAIMER,
        "high_or_critical_count": sum(1 for a in assessments if a["risk_band"] in {"high", "critical"}),
        "medium_count": sum(1 for a in assessments if a["risk_band"] == "medium"),
        "low_count": sum(1 for a in assessments if a["risk_band"] == "low"),
        "items": assessments,
    }


@router.post("/shipments/{shipment_id}/risk/recalculate")
def recalculate_shipment_risk(
    shipment_id: str,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == ctx.organization.id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    ra = assess_shipment_risk(db, org_id=ctx.organization.id, shipment=shipment)
    record_audit_event(
        db,
        action="risk.recalculated",
        entity_type="shipment",
        entity_id=shipment.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"overall_risk_score": ra.overall_risk_score, "risk_band": ra.risk_band},
    )
    db.commit()
    db.refresh(ra)
    return ra


@router.get("/cargo/inspections")
def list_cargo_inspections(
    shipment_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(CargoInspection).filter(CargoInspection.organization_id == ctx.organization.id)
    if shipment_id:
        q = q.filter(CargoInspection.shipment_id == shipment_id)
    rows = q.order_by(CargoInspection.created_at.desc()).all()
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": r.id,
            "shipment_id": r.shipment_id,
            "shipment_reference": ships.get(r.shipment_id, r.shipment_id[:8]),
            "inspector_name": r.inspector_name,
            "inspection_stage": r.inspection_stage,
            "seal_number": r.seal_number,
            "seal_intact": r.seal_intact,
            "packaging_condition": r.packaging_condition,
            "quantity_expected": r.quantity_expected,
            "quantity_observed": r.quantity_observed,
            "shortage_qty": r.shortage_qty,
            "damage_detected": r.damage_detected,
            "notes": r.notes,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/cargo/inspections", status_code=201)
def create_cargo_inspection(
    payload: CargoInspectionCreate,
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

    shortage = 0.0
    if payload.quantity_expected is not None and payload.quantity_observed is not None:
        shortage = max(0.0, float(payload.quantity_expected) - float(payload.quantity_observed))

    insp = CargoInspection(
        organization_id=ctx.organization.id,
        shipment_id=shipment.id,
        inspector_name=payload.inspector_name.strip(),
        inspection_stage=payload.inspection_stage,
        seal_number=payload.seal_number,
        seal_intact=payload.seal_intact,
        packaging_condition=payload.packaging_condition,
        quantity_expected=payload.quantity_expected,
        quantity_observed=payload.quantity_observed,
        shortage_qty=shortage,
        damage_detected=payload.damage_detected,
        notes=payload.notes,
        inspected_by_id=ctx.user.id,
    )
    db.add(insp)
    db.flush()

    if payload.damage_detected or not payload.seal_intact or shortage > 0:
        inc_type = (
            "seal_tamper"
            if not payload.seal_intact
            else "damage"
            if payload.damage_detected
            else "shortage"
        )
        inc = CargoIncident(
            organization_id=ctx.organization.id,
            shipment_id=shipment.id,
            inspection_id=insp.id,
            incident_type=inc_type,
            severity="high" if (not payload.seal_intact or payload.damage_detected) else "medium",
            description=(
                f"Inspection at {payload.inspection_stage} by {payload.inspector_name}: "
                f"seal_intact={payload.seal_intact}, packaging={payload.packaging_condition}, shortage={shortage}"
            ),
            status="open",
        )
        db.add(inc)

    record_audit_event(
        db,
        action="cargo_inspection.recorded",
        entity_type="cargo_inspection",
        entity_id=insp.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"damage_detected": insp.damage_detected, "shortage_qty": insp.shortage_qty},
    )
    db.commit()
    db.refresh(insp)
    return insp


@router.get("/cargo/incidents")
def list_cargo_incidents(
    shipment_id: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(CargoIncident).filter(CargoIncident.organization_id == ctx.organization.id)
    if shipment_id:
        q = q.filter(CargoIncident.shipment_id == shipment_id)
    rows = q.order_by(CargoIncident.created_at.desc()).all()
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": r.id,
            "shipment_id": r.shipment_id,
            "shipment_reference": ships.get(r.shipment_id, r.shipment_id[:8]),
            "incident_type": r.incident_type,
            "severity": r.severity,
            "description": r.description,
            "corrective_action": r.corrective_action,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/cargo/incidents/{incident_id}/resolve")
def resolve_cargo_incident(
    incident_id: str,
    payload: IncidentResolvePayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    inc = (
        db.query(CargoIncident)
        .filter(CargoIncident.id == incident_id, CargoIncident.organization_id == ctx.organization.id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Cargo incident not found.")
    inc.status = "resolved"
    inc.corrective_action = payload.corrective_action.strip()
    inc.resolved_by_id = ctx.user.id
    record_audit_event(
        db,
        action="cargo_incident.resolved",
        entity_type="cargo_incident",
        entity_id=inc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    return {"id": inc.id, "status": inc.status}


@router.get("/iot/devices")
def list_iot_devices(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(IoTDevice)
        .filter(IoTDevice.organization_id == ctx.organization.id)
        .order_by(IoTDevice.created_at.desc())
        .all()
    )
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": d.id,
            "device_uid": d.device_uid,
            "device_type": d.device_type,
            "assigned_shipment_id": d.assigned_shipment_id,
            "shipment_reference": ships.get(d.assigned_shipment_id or ""),
            "temp_min_c": d.temp_min_c,
            "temp_max_c": d.temp_max_c,
            "humidity_max_pct": d.humidity_max_pct,
            "is_simulated_device": d.is_simulated_device,
            "status": d.status,
            "last_seen_at": d.last_seen_at,
        }
        for d in rows
    ]


@router.post("/iot/devices", status_code=201)
def register_iot_device(
    payload: IoTDeviceCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    if payload.assigned_shipment_id:
        sh = (
            db.query(Shipment)
            .filter(
                Shipment.id == payload.assigned_shipment_id,
                Shipment.organization_id == ctx.organization.id,
            )
            .first()
        )
        if not sh:
            raise HTTPException(status_code=404, detail="Assigned shipment not found.")
    existing = (
        db.query(IoTDevice)
        .filter(
            IoTDevice.organization_id == ctx.organization.id,
            IoTDevice.device_uid == payload.device_uid.strip(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Device UID already registered.")
    dev = IoTDevice(
        organization_id=ctx.organization.id,
        device_uid=payload.device_uid.strip(),
        device_type=payload.device_type,
        assigned_shipment_id=payload.assigned_shipment_id,
        temp_min_c=payload.temp_min_c,
        temp_max_c=payload.temp_max_c,
        humidity_max_pct=payload.humidity_max_pct,
        is_simulated_device=payload.is_simulated_device,
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return dev


@router.get("/iot/telemetry")
def list_telemetry(
    shipment_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = db.query(TelemetryRecord).filter(TelemetryRecord.organization_id == ctx.organization.id)
    if shipment_id:
        q = q.filter(TelemetryRecord.shipment_id == shipment_id)
    rows = q.order_by(TelemetryRecord.recorded_at.desc()).limit(limit).all()
    devices = {
        d.id: d.device_uid
        for d in db.query(IoTDevice).filter(IoTDevice.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": r.id,
            "device_id": r.device_id,
            "device_uid": devices.get(r.device_id, r.device_id[:8]),
            "shipment_id": r.shipment_id,
            "recorded_at": r.recorded_at,
            "temperature_c": r.temperature_c,
            "humidity_pct": r.humidity_pct,
            "shock_g": r.shock_g,
            "door_open": r.door_open,
            "is_simulated": r.is_simulated,
            "excursion_flag": r.excursion_flag,
            "excursion_reason": r.excursion_reason,
        }
        for r in rows
    ]


@router.post("/iot/telemetry", status_code=201)
def ingest_telemetry(
    payload: TelemetryIngestPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    dev = (
        db.query(IoTDevice)
        .filter(
            IoTDevice.id == payload.device_id,
            IoTDevice.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not dev:
        raise HTTPException(status_code=404, detail="IoT device not found.")
    rec = evaluate_telemetry_record(
        db,
        org_id=ctx.organization.id,
        device=dev,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        shock_g=payload.shock_g,
        door_open=payload.door_open,
        lat=payload.lat,
        lng=payload.lng,
        is_simulated=payload.is_simulated,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


@router.post("/iot/devices/{device_id}/simulate", status_code=201)
def simulate_device_telemetry(
    device_id: str,
    payload: SimulateTelemetryPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    dev = (
        db.query(IoTDevice)
        .filter(IoTDevice.id == device_id, IoTDevice.organization_id == ctx.organization.id)
        .first()
    )
    if not dev:
        raise HTTPException(status_code=404, detail="IoT device not found.")
    reading = simulate_cold_chain_reading(dev, trigger_excursion=payload.trigger_excursion)
    rec = evaluate_telemetry_record(
        db,
        org_id=ctx.organization.id,
        device=dev,
        temperature_c=reading["temperature_c"],
        humidity_pct=reading["humidity_pct"],
        shock_g=reading["shock_g"],
        door_open=reading["door_open"],
        lat=None,
        lng=None,
        is_simulated=True,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/workflows/rules")
def list_workflow_rules(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    rules = (
        db.query(WorkflowRule)
        .filter(WorkflowRule.organization_id == ctx.organization.id)
        .order_by(WorkflowRule.created_at.desc())
        .all()
    )
    execs = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.organization_id == ctx.organization.id)
        .order_by(WorkflowExecution.created_at.desc())
        .limit(30)
        .all()
    )
    return {"rules": rules, "executions": execs}


@router.post("/workflows/rules", status_code=201)
def create_workflow_rule(
    payload: WorkflowRuleCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN)),
    db: Session = Depends(get_db),
):
    rule = WorkflowRule(
        organization_id=ctx.organization.id,
        name=payload.name.strip(),
        trigger_event=payload.trigger_event.strip(),
        condition_json=payload.condition_json,
        action_type=payload.action_type.strip(),
        requires_human_approval=payload.requires_human_approval,
        created_by_id=ctx.user.id,
    )
    db.add(rule)
    db.flush()
    record_audit_event(
        db,
        action="workflow_rule.created",
        entity_type="workflow_rule",
        entity_id=rule.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/workflows/rules/{rule_id}/toggle")
def toggle_workflow_rule(
    rule_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN)),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(WorkflowRule)
        .filter(WorkflowRule.id == rule_id, WorkflowRule.organization_id == ctx.organization.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Workflow rule not found.")
    rule.is_active = not rule.is_active
    db.commit()
    return {"id": rule.id, "is_active": rule.is_active}


@router.post("/workflows/rules/{rule_id}/trigger", status_code=201)
def trigger_workflow(
    rule_id: str,
    payload: WorkflowTriggerPayload,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(WorkflowRule)
        .filter(WorkflowRule.id == rule_id, WorkflowRule.organization_id == ctx.organization.id)
        .first()
    )
    if not rule or not rule.is_active:
        raise HTTPException(status_code=404, detail="Active workflow rule not found.")
    ex = trigger_workflow_rule(
        db,
        org_id=ctx.organization.id,
        rule=rule,
        shipment_id=payload.shipment_id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(ex)
    return ex


@router.post("/workflows/executions/{execution_id}/approve")
def approve_workflow_execution(
    execution_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    ex = (
        db.query(WorkflowExecution)
        .filter(
            WorkflowExecution.id == execution_id,
            WorkflowExecution.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Workflow execution not found.")
    ex.status = "executed"
    ex.approved_by_id = ctx.user.id
    ex.executed_at = datetime.now(UTC)
    record_audit_event(
        db,
        action="workflow.approved_and_executed",
        entity_type="workflow_execution",
        entity_id=ex.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    return {"id": ex.id, "status": ex.status}


@router.get("/agents/runs")
def list_agent_runs(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    return (
        db.query(AIAgentRun)
        .filter(AIAgentRun.organization_id == ctx.organization.id)
        .order_by(AIAgentRun.created_at.desc())
        .limit(25)
        .all()
    )


@router.post("/agents/run", status_code=201)
def trigger_ai_agent(
    payload: AgentRunPayload,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    run = run_controlled_agent(
        db,
        org=ctx.organization,
        user=ctx.user,
        agent_type=payload.agent_type,
        shipment_id=payload.shipment_id,
    )
    db.commit()
    db.refresh(run)
    return run


@router.post("/agents/runs/{run_id}/approve")
def approve_agent_run(
    run_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    run = (
        db.query(AIAgentRun)
        .filter(AIAgentRun.id == run_id, AIAgentRun.organization_id == ctx.organization.id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    run.status = "approved"
    run.approved_by_id = ctx.user.id
    record_audit_event(
        db,
        action="ai_agent.approved",
        entity_type="ai_agent_run",
        entity_id=run.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    return {"id": run.id, "status": run.status}

