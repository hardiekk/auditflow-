from typing import Any

from sqlalchemy.orm import Session

from app.models.fleet_routing import DockSession, Facility, WaitingTimeRecord
from app.models.operations import OperationalStatus
from app.models.shipment import Shipment


def compute_delay_intelligence(db: Session, org_id: str) -> dict[str, Any]:
    """Compute dock-to-delivery waiting time, SLA breaches, and delay causes."""
    sessions = (
        db.query(DockSession, Facility.name, Shipment.reference_number)
        .join(Facility, Facility.id == DockSession.facility_id)
        .join(Shipment, Shipment.id == DockSession.shipment_id)
        .filter(DockSession.organization_id == org_id)
        .order_by(DockSession.created_at.desc())
        .all()
    )
    wait_records = (
        db.query(WaitingTimeRecord)
        .filter(WaitingTimeRecord.organization_id == org_id)
        .all()
    )
    delayed_shipments = (
        db.query(Shipment)
        .filter(
            Shipment.organization_id == org_id,
            Shipment.is_archived.is_(False),
            Shipment.operational_status == OperationalStatus.DELAYED.value,
        )
        .all()
    )

    avg_wait = (
        round(sum(ds.waiting_minutes for ds, _, _ in sessions) / len(sessions), 1)
        if sessions
        else 0.0
    )
    sla_breaches = sum(1 for w in wait_records if w.breached_sla)

    by_stage: dict[str, list[float]] = {}
    for w in wait_records:
        by_stage.setdefault(w.stage, []).append(w.duration_minutes)

    stage_breakdown = [
        {
            "stage": st,
            "avg_minutes": round(sum(vals) / len(vals), 1),
            "breaches": sum(1 for w in wait_records if w.stage == st and w.breached_sla),
        }
        for st, vals in by_stage.items()
    ]

    cause_counts: dict[str, int] = {}
    for ds, _, _ in sessions:
        if ds.delay_cause:
            cause_counts[ds.delay_cause] = cause_counts.get(ds.delay_cause, 0) + 1

    return {
        "total_dock_sessions": len(sessions),
        "avg_waiting_minutes": avg_wait,
        "sla_breaches": sla_breaches,
        "delayed_shipments_count": len(delayed_shipments),
        "stage_breakdown": stage_breakdown,
        "delay_causes": [
            {"cause": c, "count": n}
            for c, n in sorted(cause_counts.items(), key=lambda x: x[1], reverse=True)
        ],
        "recent_sessions": [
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
            for ds, fname, sref in sessions[:25]
        ],
    }

