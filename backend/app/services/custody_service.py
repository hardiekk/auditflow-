from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.models.operations import CustodyHandover, OperationalStatus
from app.models.shipment import Shipment


def evaluate_handover_status(
    *,
    condition_status: str,
    quantity_expected: Decimal | None,
    quantity_received: Decimal | None,
    acknowledgment_type: str,
    has_evidence: bool,
) -> tuple[bool, str]:
    """Compute discrepancy_flag and verification_status for a custody handover."""
    qty_mismatch = (
        quantity_expected is not None
        and quantity_received is not None
        and quantity_expected != quantity_received
    )
    condition_bad = condition_status in {"damaged", "shortage"}
    discrepancy = qty_mismatch or condition_bad
    if discrepancy:
        return True, "discrepancy"
    if acknowledgment_type == "pending" and not has_evidence:
        return False, "pending_proof"
    return False, "verified"


def detect_shipment_custody_anomalies(
    handovers: list[CustodyHandover],
    shipment: Shipment,
) -> list[dict[str, Any]]:
    """Analyze a shipment's ordered custody handovers for gaps, missing proof, and mismatches."""
    anomalies: list[dict[str, Any]] = []
    ordered = sorted(handovers, key=lambda h: (h.sequence_no, h.handed_over_at))

    if not ordered and shipment.operational_status in {
        OperationalStatus.IN_TRANSIT.value,
        OperationalStatus.AT_WAREHOUSE.value,
        OperationalStatus.DELIVERED.value,
        OperationalStatus.DELAYED.value,
    }:
        anomalies.append(
            {
                "type": "missing_handovers",
                "severity": "high",
                "shipment_id": shipment.id,
                "reference_number": shipment.reference_number,
                "description": (
                    f"Shipment {shipment.reference_number} is '{shipment.operational_status}' "
                    "with zero recorded custody handovers."
                ),
            }
        )
        return anomalies

    prev: CustodyHandover | None = None
    for ho in ordered:
        if ho.quantity_expected is not None and ho.quantity_received is not None:
            if ho.quantity_expected != ho.quantity_received:
                anomalies.append(
                    {
                        "type": "quantity_difference",
                        "severity": "critical",
                        "shipment_id": shipment.id,
                        "reference_number": shipment.reference_number,
                        "handover_id": ho.id,
                        "description": (
                            f"Handover #{ho.sequence_no} at {ho.location_name}: expected "
                            f"{ho.quantity_expected} {ho.unit or ''}, received {ho.quantity_received}."
                        ),
                    }
                )
        if ho.condition_status in {"damaged", "shortage"}:
            anomalies.append(
                {
                    "type": "condition_incident",
                    "severity": "high",
                    "shipment_id": shipment.id,
                    "reference_number": shipment.reference_number,
                    "handover_id": ho.id,
                    "description": (
                        f"Handover #{ho.sequence_no} reported cargo condition '{ho.condition_status}' "
                        f"at {ho.location_name}."
                    ),
                }
            )
        if ho.acknowledgment_type == "pending" and len(ho.evidence_items) == 0:
            anomalies.append(
                {
                    "type": "missing_proof_of_receipt",
                    "severity": "medium",
                    "shipment_id": shipment.id,
                    "reference_number": shipment.reference_number,
                    "handover_id": ho.id,
                    "description": (
                        f"Handover #{ho.sequence_no} ({ho.sender_name} -> {ho.receiver_name}) "
                        "lacks receiver acknowledgment or proof of receipt."
                    ),
                }
            )
        if prev is not None:
            if prev.receiver_name.strip().lower() != ho.sender_name.strip().lower():
                anomalies.append(
                    {
                        "type": "custody_chain_break",
                        "severity": "high",
                        "shipment_id": shipment.id,
                        "reference_number": shipment.reference_number,
                        "handover_id": ho.id,
                        "description": (
                            f"Custody break between #{prev.sequence_no} receiver "
                            f"('{prev.receiver_name}') and #{ho.sequence_no} sender ('{ho.sender_name}')."
                        ),
                    }
                )
            gap = ho.handed_over_at - prev.handed_over_at
            if gap > timedelta(hours=72):
                hours = round(gap.total_seconds() / 3600, 1)
                anomalies.append(
                    {
                        "type": "unusual_custody_gap",
                        "severity": "medium",
                        "shipment_id": shipment.id,
                        "reference_number": shipment.reference_number,
                        "handover_id": ho.id,
                        "description": (
                            f"{hours}h custody gap between #{prev.sequence_no} and #{ho.sequence_no}."
                        ),
                    }
                )
        prev = ho

    return anomalies


def count_org_custody_gaps(db: Session, org_id: str) -> tuple[int, list[dict[str, Any]]]:
    """Return count and anomaly items across active organization shipments."""
    shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
        .all()
    )
    all_handovers = (
        db.query(CustodyHandover)
        .filter(CustodyHandover.organization_id == org_id)
        .all()
    )
    by_ship: dict[str, list[CustodyHandover]] = {}
    for h in all_handovers:
        by_ship.setdefault(h.shipment_id, []).append(h)

    anomalies: list[dict[str, Any]] = []
    for sh in shipments:
        anomalies.extend(detect_shipment_custody_anomalies(by_ship.get(sh.id, []), sh))
    return len(anomalies), anomalies

