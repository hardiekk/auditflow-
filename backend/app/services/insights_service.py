from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models.document import ExtractedField
from app.models.operations import OperationalStatus
from app.models.shipment import Shipment
from app.models.verification import Finding, FindingStatus
from app.services.custody_service import count_org_custody_gaps


def generate_grounded_insights(db: Session, org_id: str) -> list[dict[str, Any]]:
    """Build actionable operational and compliance insights solely from real DB state."""
    insights: list[dict[str, Any]] = []
    today = date.today()

    shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
        .all()
    )
    ship_by_id = {s.id: s for s in shipments}

    # 1. Potential or active delivery delays
    delayed = [
        s
        for s in shipments
        if s.operational_status == OperationalStatus.DELAYED.value
        or (
            s.expected_delivery_date is not None
            and s.actual_delivery_date is None
            and s.expected_delivery_date < today
            and s.operational_status not in {OperationalStatus.DELIVERED.value, OperationalStatus.CLOSED.value}
        )
    ]
    if delayed:
        first = delayed[0]
        insights.append(
            {
                "id": "insight-delays",
                "category": "delay",
                "severity": "high" if len(delayed) >= 2 else "medium",
                "title": f"{len(delayed)} shipment(s) have active or past-due delivery delays",
                "explanation": (
                    f"Shipments including {', '.join(s.reference_number for s in delayed[:3])} "
                    "are marked delayed or past their expected delivery date without delivery confirmation."
                ),
                "shipment_id": first.id,
                "shipment_reference": first.reference_number,
                "evidence": f"ETA {first.expected_delivery_date or 'unscheduled'} | Status: {first.operational_status}",
                "recommended_action": "Review shipment timeline and contact assigned transporter for updated ETA.",
                "action_href": f"/shipments/{first.id}?tab=timeline",
            }
        )

    # 2. Quantity & Weight mismatches (R3 / R4 open findings)
    open_findings = (
        db.query(Finding)
        .filter(
            Finding.organization_id == org_id,
            Finding.status.in_(
                [FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value]
            ),
        )
        .order_by(Finding.created_at.desc())
        .all()
    )
    qty_findings = [f for f in open_findings if f.rule_code in {"R3", "R4"}]
    if qty_findings:
        sample = qty_findings[0]
        sh = ship_by_id.get(sample.shipment_id)
        insights.append(
            {
                "id": "insight-qty-weight",
                "category": "reconciliation",
                "severity": "critical" if any(f.severity == "critical" for f in qty_findings) else "high",
                "title": f"{len(qty_findings)} quantity or weight mismatch finding(s) require resolution",
                "explanation": sample.explanation,
                "shipment_id": sample.shipment_id,
                "shipment_reference": sh.reference_number if sh else sample.shipment_id[:8],
                "evidence": f"Expected: {sample.expected_value or '—'} vs Observed: {sample.observed_value or '—'}",
                "recommended_action": "Compare source invoice and packing list side by side and request document correction.",
                "action_href": f"/shipments/{sample.shipment_id}/compare",
            }
        )

    # 3. Certificate expiry approaching or failed (R5 or certificate_expiry_date <= today + 30d)
    r5_findings = [f for f in open_findings if f.rule_code == "R5"]
    if r5_findings:
        sample = r5_findings[0]
        sh = ship_by_id.get(sample.shipment_id)
        insights.append(
            {
                "id": "insight-cert-validity",
                "category": "compliance",
                "severity": "high",
                "title": f"{len(r5_findings)} certificate validity finding(s) detected",
                "explanation": sample.explanation,
                "shipment_id": sample.shipment_id,
                "shipment_reference": sh.reference_number if sh else sample.shipment_id[:8],
                "evidence": sample.observed_value or "Certificate validity check flagged",
                "recommended_action": "Verify certificate expiry date or upload renewed certificate version.",
                "action_href": "/findings?rule_code=R5",
            }
        )
    else:
        soon_cutoff = (today + timedelta(days=30)).isoformat()
        expiry_fields = (
            db.query(ExtractedField)
            .filter(
                ExtractedField.organization_id == org_id,
                ExtractedField.field_name == "certificate_expiry_date",
                ExtractedField.normalized_value.is_not(None),
            )
            .limit(20)
            .all()
        )
        expiring = [
            ef
            for ef in expiry_fields
            if ef.normalized_value and today.isoformat() <= ef.normalized_value <= soon_cutoff
        ]
        if expiring:
            ef = expiring[0]
            insights.append(
                {
                    "id": "insight-cert-expiring",
                    "category": "compliance",
                    "severity": "medium",
                    "title": f"{len(expiring)} extracted certificate(s) expire within 30 days",
                    "explanation": f"Certificate expiry date {ef.normalized_value} is approaching.",
                    "shipment_id": None,
                    "shipment_reference": None,
                    "evidence": f"Page {ef.source_page or 1}: {ef.raw_value}",
                    "recommended_action": "Confirm shipment clearance occurs prior to certificate expiry.",
                    "action_href": "/documents",
                }
            )

    # 4. Custody anomalies
    gap_count, anomalies = count_org_custody_gaps(db, org_id)
    if gap_count > 0:
        first_anom = anomalies[0]
        insights.append(
            {
                "id": "insight-custody",
                "category": "custody",
                "severity": first_anom["severity"],
                "title": f"{gap_count} chain-of-custody gap(s) or unverified handover(s)",
                "explanation": first_anom["description"],
                "shipment_id": first_anom["shipment_id"],
                "shipment_reference": first_anom["reference_number"],
                "evidence": f"Anomaly type: {first_anom['type'].replace('_', ' ')}",
                "recommended_action": "Attach proof of receipt or record missing custody handover.",
                "action_href": f"/shipments/{first_anom['shipment_id']}?tab=custody",
            }
        )

    # 5. Missing required documents (R1)
    r1_findings = [f for f in open_findings if f.rule_code == "R1"]
    if r1_findings:
        sample = r1_findings[0]
        sh = ship_by_id.get(sample.shipment_id)
        insights.append(
            {
                "id": "insight-missing-docs",
                "category": "documents",
                "severity": "high",
                "title": f"{len(r1_findings)} shipment(s) missing required trade documents",
                "explanation": sample.explanation,
                "shipment_id": sample.shipment_id,
                "shipment_reference": sh.reference_number if sh else sample.shipment_id[:8],
                "evidence": sample.expected_value or "Profile required document set incomplete",
                "recommended_action": "Upload missing documents to complete pre-filing verification.",
                "action_href": f"/shipments/{sample.shipment_id}",
            }
        )

    return insights
