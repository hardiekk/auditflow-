from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.config import get_settings, validate_production_readiness
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.document import AIProviderRun, Document, DocumentVersion, ExtractionJob
from app.models.fleet_routing import (
    LocationObservation,
    SubcontractAssignment,
    TransportLeg,
    Vehicle,
)
from app.models.operations import OperationalStatus, Transporter
from app.models.shipment import Shipment, ShipmentStatus
from app.models.system import AuditEvent
from app.models.verification import Finding, FindingStatus, VerificationRun
from app.services.custody_service import count_org_custody_gaps
from app.services.demo_seed import seed_demo_logistics_data
from app.services.financial_service import build_financial_overview
from app.services.insights_service import generate_grounded_insights
from app.workers.worker import get_worker_queue_stats, requeue_dead_letter_jobs

router = APIRouter(tags=["Analytics & System"])

_OP_STATUS_ORDER = [
    OperationalStatus.DRAFT.value,
    OperationalStatus.BOOKED.value,
    OperationalStatus.IN_TRANSIT.value,
    OperationalStatus.AT_WAREHOUSE.value,
    OperationalStatus.DELAYED.value,
    OperationalStatus.DELIVERED.value,
    OperationalStatus.CLOSED.value,
    OperationalStatus.EXCEPTION.value,
]


def _resolve_date_window(
    range_key: str, start_date: date | None, end_date: date | None
) -> tuple[date, date]:
    today = date.today()
    if range_key == "today":
        return today, today
    if range_key == "7d":
        return today - timedelta(days=6), today
    if range_key == "90d":
        return today - timedelta(days=89), today
    if range_key == "custom" and start_date and end_date and start_date <= end_date:
        return start_date, end_date
    return today - timedelta(days=29), today


@router.get("/dashboard/summary")
def dashboard_summary(
    range_key: str = Query("30d", alias="range"),
    start_date: date | None = None,
    end_date: date | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    org_id = ctx.organization.id
    win_start, win_end = _resolve_date_window(range_key, start_date, end_date)
    span_days = max(1, (win_end - win_start).days + 1)
    prev_end = win_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    all_shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
        .all()
    )
    all_transporters = (
        db.query(Transporter).filter(Transporter.organization_id == org_id).all()
    )
    transporters = {t.id: t.name for t in all_transporters}
    vehicles = {
        v.id: v.registration_no
        for v in db.query(Vehicle).filter(Vehicle.organization_id == org_id).all()
    }
    all_legs = db.query(TransportLeg).filter(TransportLeg.organization_id == org_id).all()
    leg_by_ship: dict[str, TransportLeg] = {}
    for leg in all_legs:
        if leg.shipment_id not in leg_by_ship:
            leg_by_ship[leg.shipment_id] = leg

    recent_locs = (
        db.query(LocationObservation)
        .filter(LocationObservation.organization_id == org_id)
        .order_by(LocationObservation.observed_at.desc())
        .limit(20)
        .all()
    )
    unauth_subcontracts = (
        db.query(SubcontractAssignment)
        .filter(
            SubcontractAssignment.organization_id == org_id,
            SubcontractAssignment.unauthorized_flag.is_(True),
        )
        .count()
    )

    total_shipments = len(all_shipments)
    awaiting_processing = sum(
        1
        for s in all_shipments
        if s.status
        in {
            ShipmentStatus.DRAFT.value,
            ShipmentStatus.DOCUMENTS_UPLOADED.value,
            ShipmentStatus.PROCESSING.value,
        }
    )
    requiring_review = sum(
        1
        for s in all_shipments
        if s.status
        in {
            ShipmentStatus.PENDING_REVIEW.value,
            ShipmentStatus.VERIFIED_FAILED.value,
            ShipmentStatus.NEEDS_CORRECTION.value,
        }
    )
    completed_runs = (
        db.query(VerificationRun).filter(VerificationRun.organization_id == org_id).count()
    )
    open_findings = (
        db.query(Finding)
        .filter(
            Finding.organization_id == org_id,
            Finding.status.in_(
                [
                    FindingStatus.OPEN.value,
                    FindingStatus.IN_REVIEW.value,
                    FindingStatus.REOPENED.value,
                ]
            ),
        )
        .all()
    )
    open_discrepancies = len(open_findings)
    high_priority_findings = sum(1 for f in open_findings if f.severity in {"critical", "high"})
    documents_processed = db.query(Document).filter(Document.organization_id == org_id).count()
    corrected_documents = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.organization_id == org_id, DocumentVersion.version_number > 1)
        .count()
    )

    active_shipments = [
        s
        for s in all_shipments
        if s.operational_status not in {OperationalStatus.CLOSED.value, OperationalStatus.DELIVERED.value}
    ]
    curr_created = [
        s for s in all_shipments if win_start <= s.created_at.date() <= win_end
    ]
    prev_created = [
        s for s in all_shipments if prev_start <= s.created_at.date() <= prev_end
    ]
    active_delta_pct = (
        round(((len(curr_created) - len(prev_created)) / len(prev_created)) * 100, 1)
        if prev_created
        else None
    )

    pending_ops = sum(
        1
        for s in all_shipments
        if s.operational_status in {OperationalStatus.DRAFT.value, OperationalStatus.BOOKED.value}
    )
    pending_total = sum(
        1
        for s in all_shipments
        if s.status
        in {
            ShipmentStatus.DRAFT.value,
            ShipmentStatus.DOCUMENTS_UPLOADED.value,
            ShipmentStatus.PENDING_REVIEW.value,
            ShipmentStatus.NEEDS_CORRECTION.value,
        }
        or s.operational_status in {OperationalStatus.DRAFT.value, OperationalStatus.BOOKED.value}
    )

    delivered = [
        s
        for s in all_shipments
        if s.operational_status in {OperationalStatus.DELIVERED.value, OperationalStatus.CLOSED.value}
        or s.actual_delivery_date is not None
    ]
    on_time_eval = [
        s for s in delivered if s.expected_delivery_date is not None and s.actual_delivery_date is not None
    ]
    on_time_hits = [
        s for s in on_time_eval if s.actual_delivery_date <= s.expected_delivery_date  # type: ignore[operator]
    ]
    on_time_pct = (
        round((len(on_time_hits) / len(on_time_eval)) * 100, 1) if on_time_eval else None
    )

    today = date.today()
    delay_hours_list: list[float] = []
    delayed_count = 0
    for s in all_shipments:
        if s.delay_hours_cached is not None and s.delay_hours_cached > 0:
            delay_hours_list.append(float(s.delay_hours_cached))
            delayed_count += 1
        elif (
            s.expected_delivery_date is not None
            and s.actual_delivery_date is None
            and s.expected_delivery_date < today
            and s.operational_status not in {OperationalStatus.DELIVERED.value, OperationalStatus.CLOSED.value}
        ):
            delay_hours_list.append(float((today - s.expected_delivery_date).days * 24))
            delayed_count += 1
        elif s.operational_status == OperationalStatus.DELAYED.value:
            delayed_count += 1
    avg_delay_hours = (
        round(sum(delay_hours_list) / len(delay_hours_list), 1) if delay_hours_list else 0.0
    )

    bucket_days = min(span_days, 30)
    series_start = win_end - timedelta(days=bucket_days - 1)
    performance_series = []
    for i in range(bucket_days):
        d = series_start + timedelta(days=i)
        created_d = sum(1 for s in all_shipments if s.created_at.date() == d)
        delivered_d = sum(
            1
            for s in all_shipments
            if (s.actual_delivery_date == d)
            or (
                s.operational_status == OperationalStatus.DELIVERED.value
                and s.updated_at.date() == d
            )
        )
        delayed_d = sum(
            1
            for s in all_shipments
            if s.operational_status == OperationalStatus.DELAYED.value
            and (s.expected_delivery_date == d or s.updated_at.date() == d)
        )
        pending_d = sum(
            1
            for s in all_shipments
            if s.created_at.date() == d
            and s.operational_status in {OperationalStatus.DRAFT.value, OperationalStatus.BOOKED.value}
        )
        performance_series.append(
            {
                "date": d.isoformat(),
                "label": d.strftime("%b %d"),
                "created": created_d,
                "delivered": delivered_d,
                "delayed": delayed_d,
                "pending": pending_d,
            }
        )

    status_rows = (
        db.query(Shipment.status, func.count(Shipment.id))
        .filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
        .group_by(Shipment.status)
        .all()
    )
    op_counts: dict[str, int] = {st: 0 for st in _OP_STATUS_ORDER}
    for s in all_shipments:
        key = s.operational_status if s.operational_status in op_counts else "draft"
        op_counts[key] += 1

    cat_rows = (
        db.query(Finding.category, func.count(Finding.id))
        .filter(Finding.organization_id == org_id)
        .group_by(Finding.category)
        .all()
    )

    custody_gap_count, _ = count_org_custody_gaps(db, org_id)
    fin_overview = build_financial_overview(db, org_id)
    operational_exceptions = {
        "critical_exceptions": sum(1 for f in open_findings if f.severity == "critical"),
        "missing_documents": sum(1 for f in open_findings if f.rule_code == "R1"),
        "shipment_delays": delayed_count,
        "quantity_mismatches": sum(1 for f in open_findings if f.rule_code == "R3"),
        "weight_mismatches": sum(1 for f in open_findings if f.rule_code == "R4"),
        "custody_gaps": custody_gap_count,
        "expired_certificates": sum(1 for f in open_findings if f.rule_code == "R5"),
        "financial_discrepancies": fin_overview["financial_discrepancies_count"],
    }

    high_risk = sum(1 for s in all_shipments if (s.risk_score_cached or 0) >= 50)
    medium_risk = sum(1 for s in all_shipments if 20 <= (s.risk_score_cached or 0) < 50)
    low_risk = sum(
        1 for s in all_shipments if s.risk_score_cached is not None and s.risk_score_cached < 20
    )
    unassessed = sum(1 for s in all_shipments if s.risk_score_cached is None)

    recent_shipments = sorted(
        all_shipments, key=lambda s: s.updated_at or s.created_at, reverse=True
    )[:10]

    recent_activities = (
        db.query(AuditEvent)
        .filter(AuditEvent.organization_id == org_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(10)
        .all()
    )
    jobs = (
        db.query(ExtractionJob.status, func.count(ExtractionJob.id))
        .filter(ExtractionJob.organization_id == org_id)
        .group_by(ExtractionJob.status)
        .all()
    )

    return {
        "window": {
            "range": range_key,
            "start_date": win_start.isoformat(),
            "end_date": win_end.isoformat(),
        },
        "metrics": {
            "total_shipments": total_shipments,
            "awaiting_processing": awaiting_processing,
            "completed_verification_runs": completed_runs,
            "requiring_review": requiring_review,
            "open_discrepancies": open_discrepancies,
            "high_priority_findings": high_priority_findings,
            "documents_processed": documents_processed,
            "recently_corrected_documents": corrected_documents,
        },
        "kpi": {
            "active_shipments": {
                "value": len(active_shipments),
                "total_shipments": total_shipments,
                "delta_pct": active_delta_pct,
                "period_created": len(curr_created),
                "previous_period_created": len(prev_created),
            },
            "in_transit_shipments": {
                "value": op_counts[OperationalStatus.IN_TRANSIT.value],
                "at_warehouse": op_counts[OperationalStatus.AT_WAREHOUSE.value],
            },
            "pending_shipments": {
                "value": pending_total,
                "pending_doc_verification": awaiting_processing + requiring_review,
                "pending_milestones": pending_ops,
            },
            "on_time_delivery": {
                "value_pct": on_time_pct,
                "evaluated_count": len(on_time_eval),
                "on_time_count": len(on_time_hits),
            },
            "delayed_shipments": {
                "value": delayed_count,
                "avg_delay_hours": avg_delay_hours,
            },
            "high_risk_shipments": {
                "value": high_risk,
                "medium_risk": medium_risk,
            },
            "pending_document_verification": {
                "value": awaiting_processing + requiring_review,
                "awaiting_processing": awaiting_processing,
                "requiring_review": requiring_review,
            },
            "open_operational_exceptions": {
                "value": open_discrepancies + custody_gap_count + delayed_count + unauth_subcontracts,
                "open_findings": open_discrepancies,
                "custody_gaps": custody_gap_count,
            },
            "financial_discrepancies": {
                "value": fin_overview["financial_discrepancies_count"],
                "potential_overcharge": fin_overview["potential_overcharge"],
                "expense_leakage_amount": fin_overview["expense_leakage_amount"],
                "total_freight_billed": fin_overview["total_freight_billed"],
            },
            "freight_overview": fin_overview,
            "avg_delivery_delay": {
                "hours": avg_delay_hours,
                "delayed_count": delayed_count,
                "warning": delayed_count > 0 or avg_delay_hours > 0,
            },
        },
        "transporter_performance": [
            {
                "id": t.id,
                "name": t.name,
                "code": t.code,
                "rating_score": t.rating_score,
                "shipment_count": sum(1 for s in all_shipments if s.transporter_id == t.id),
                "delayed_count": sum(
                    1
                    for s in all_shipments
                    if s.transporter_id == t.id and s.operational_status == OperationalStatus.DELAYED.value
                ),
            }
            for t in all_transporters[:6]
        ],
        "upcoming_milestones": [
            {
                "shipment_id": s.id,
                "reference_number": s.reference_number,
                "destination": s.destination_country or "—",
                "expected_delivery_date": s.expected_delivery_date,
                "operational_status": s.operational_status,
            }
            for s in sorted(
                [x for x in all_shipments if x.expected_delivery_date is not None],
                key=lambda x: x.expected_delivery_date,  # type: ignore[arg-type, return-value]
            )[:6]
        ],
        "map_preview": [
            {
                "shipment_id": loc.shipment_id,
                "lat": loc.lat,
                "lng": loc.lng,
                "location_name": loc.location_name,
                "is_simulated": loc.is_simulated,
                "deviation_flag": loc.deviation_flag,
            }
            for loc in recent_locs[:8]
        ],
        "performance_series": performance_series,
        "operational_status_distribution": [
            {"status": st, "count": op_counts[st]} for st in _OP_STATUS_ORDER
        ],
        "shipment_status_distribution": [{"status": s, "count": c} for s, c in status_rows],
        "discrepancies_by_category": [{"category": cat, "count": c} for cat, c in cat_rows],
        "operational_exceptions": operational_exceptions,
        "risk_overview": {
            "high_risk": high_risk,
            "medium_risk": medium_risk,
            "low_risk": low_risk,
            "unassessed": unassessed,
            "categories": [{"category": cat, "count": c} for cat, c in cat_rows],
            "disclaimer": (
                "Internal review-priority scores only. Not legal determinations or proof of fraud."
            ),
        },
        "insights": generate_grounded_insights(db, org_id),
        "processing_jobs_status": {st: cnt for st, cnt in jobs},
        "recent_shipments": [
            {
                "id": sh.id,
                "reference_number": sh.reference_number,
                "direction": sh.direction,
                "customer_name": sh.customer_name or sh.importer_name,
                "exporter_name": sh.exporter_name,
                "importer_name": sh.importer_name,
                "origin_country": sh.origin_country,
                "destination_country": sh.destination_country,
                "transporter_name": transporters.get(sh.transporter_id) if sh.transporter_id else None,
                "vehicle_reg": vehicles.get(leg_by_ship[sh.id].vehicle_id)
                if sh.id in leg_by_ship and leg_by_ship[sh.id].vehicle_id
                else None,
                "operational_status": sh.operational_status,
                "expected_delivery_date": sh.expected_delivery_date,
                "risk_score": sh.risk_score_cached,
                "status": sh.status,
                "created_at": sh.created_at,
                "updated_at": sh.updated_at,
            }
            for sh in recent_shipments
        ],
        "recent_activities": [
            {
                "id": ev.id,
                "action": ev.action,
                "entity_type": ev.entity_type,
                "entity_id": ev.entity_id,
                "created_at": ev.created_at,
            }
            for ev in recent_activities
        ],
    }


@router.post("/demo/seed")
def seed_demo_data(
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    return seed_demo_logistics_data(db, ctx.organization.id, ctx.user.id)


@router.get("/audit-logs")
def list_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    action: str | None = None,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.AUDITOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    q = db.query(AuditEvent).filter(AuditEvent.organization_id == ctx.organization.id)
    if action:
        q = q.filter(AuditEvent.action.ilike(f"%{action}%"))
    total = q.count()
    items = (
        q.order_by(AuditEvent.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": e.id,
                "user_id": e.user_id,
                "action": e.action,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "correlation_id": e.correlation_id,
                "before_state": e.before_state,
                "after_state": e.after_state,
                "created_at": e.created_at,
            }
            for e in items
        ],
    }


@router.get("/system/status")
def system_status(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    recent_jobs = (
        db.query(ExtractionJob)
        .filter(ExtractionJob.organization_id == ctx.organization.id)
        .order_by(ExtractionJob.created_at.desc())
        .limit(20)
        .all()
    )
    recent_ai_runs = (
        db.query(AIProviderRun)
        .filter(AIProviderRun.organization_id == ctx.organization.id)
        .order_by(AIProviderRun.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "ai_provider": settings.AI_PROVIDER,
        "ai_model": settings.OPENROUTER_MODEL if settings.AI_PROVIDER == "openrouter" else settings.GEMINI_MODEL,
        "ai_degraded": settings.AI_PROVIDER == "none",
        "redis_configured": bool(settings.REDIS_URL),
        "worker_queue": get_worker_queue_stats(),
        "production_readiness": validate_production_readiness(settings),
        "recent_jobs": [
            {
                "id": j.id,
                "document_version_id": j.document_version_id,
                "status": j.status,
                "attempts": j.attempts,
                "processing_ms": j.processing_ms,
                "error_message": j.error_message,
                "created_at": j.created_at,
            }
            for j in recent_jobs
        ],
        "recent_ai_runs": [
            {
                "id": r.id,
                "provider": r.provider,
                "model_name": r.model_name,
                "status": r.status,
                "latency_ms": r.latency_ms,
                "output_valid": r.output_valid,
                "error_message": r.error_message,
                "created_at": r.created_at,
            }
            for r in recent_ai_runs
        ],
    }


@router.post("/system/worker/requeue-dlq")
def requeue_dlq(
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN)),
):
    moved = requeue_dead_letter_jobs()
    return {"requeued_count": moved}
