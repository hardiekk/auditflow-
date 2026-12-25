import json
import re
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.document_ai.providers import CopilotCompletionResult, get_ai_provider
from app.models.auth import Organization, User
from app.models.copilot import AIConversation, AIMessage
from app.models.document import Document
from app.models.ecosystem_stage5 import CarbonEmissionRecord
from app.models.financial import ExpenseTransaction, FreightInvoice, ShipmentFinancialClosure
from app.models.fleet_routing import (
    DockSession,
    LocationObservation,
    Route,
    SubcontractAssignment,
)
from app.models.intelligence_stage4 import CargoIncident, TelemetryRecord
from app.models.operations import CustodyHandover, OperationalStatus, ShipmentEvent, Transporter
from app.models.shipment import Shipment
from app.models.system import OrganizationSetting
from app.models.verification import Finding, FindingStatus
from app.services.audit import record_audit_event
from app.services.custody_service import count_org_custody_gaps
from app.services.financial_service import build_financial_overview

ORG_DATA_INTENTS = {
    "shipment_query",
    "document_query",
    "findings_query",
    "custody_query",
    "risk_query",
    "logistics_query",
    "report_query",
    "financial_query",
}

NO_DB_INTENTS = {
    "greeting",
    "general_conversation",
    "product_help",
    "general_business_question",
    "out_of_scope",
}

_SHIP_REF_RE = re.compile(r"\b((?:SHP|DEMO-LOG)-[A-Za-z0-9-]+)\b", re.IGNORECASE)

_GREETING_RE = re.compile(
    r"^(hi+|hey+|hello+|hola|namaste|namaskar|good\s+(morning|afternoon|evening)|"
    r"hii+|yo|kaise\s+ho(\s+bhai)?|kya\s+haal(\s+hai)?)[!.,? ]*$",
    re.IGNORECASE,
)


def classify_intent(question: str, *, has_active_shipment_context: bool) -> tuple[str, str | None]:
    """Classify user query into one of 12 intents and extract explicit shipment ref if present."""
    q = " ".join(question.strip().split())
    lower = q.lower()
    ref_match = _SHIP_REF_RE.search(q)
    detected_ref = ref_match.group(1).upper() if ref_match else None

    if not detected_ref and _GREETING_RE.match(lower):
        return "greeting", None

    if not detected_ref and any(
        phrase in lower
        for phrase in (
            "how are you",
            "who are you",
            "thank you",
            "thanks",
            "shukriya",
            "dhanyavad",
            "nice to meet",
            "good job",
            "theek ho",
            "kya haal hai",
            "bye",
            "goodbye",
        )
    ) and len(lower.split()) <= 10:
        return "general_conversation", None

    if not detected_ref and any(
        phrase in lower
        for phrase in (
            "what can you do",
            "explain auditflow",
            "about auditflow",
            "what is auditflow",
            "how does auditflow",
            "kya kar sakte",
            "how can you help",
            "your capabilities",
            "supported modules",
            "what rules does auditflow",
        )
    ):
        return "product_help", None

    # Conceptual logistics/trade questions (when NOT querying org records)
    is_conceptual = any(
        lower.startswith(prefix)
        for prefix in (
            "what is ",
            "what are ",
            "explain ",
            "define ",
            "difference between ",
            "meaning of ",
            "how does ",
            "tell me about ",
        )
    )
    has_org_scope_words = any(
        w in lower
        for w in (
            "our ",
            "my ",
            "this shipment",
            "that shipment",
            "its ",
            "show ",
            "find ",
            "list ",
            "which ",
            "open ",
            "delayed",
            "missing",
            "today",
            "mismatch",
            "high-risk",
            "high risk",
        )
    )
    if is_conceptual and not detected_ref and not has_org_scope_words:
        if any(k in lower for k in ("r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "r10", "auditflow", "control tower")):
            return "product_help", None
        if any(
            k in lower
            for k in (
                "bill of lading",
                "air waybill",
                "incoterms",
                "fob",
                "cif",
                "demurrage",
                "detention",
                "hs code",
                "custody",
                "freight",
                "customs",
                "certificate of origin",
                "packing list",
                "commercial invoice",
                "logistics",
                "supply chain",
                "cold chain",
                "eway",
                "e-way",
            )
        ):
            return "general_business_question", None

    if not detected_ref and any(
        k in lower
        for k in (
            "weather",
            "cricket",
            "football",
            "stock price",
            "bitcoin",
            "recipe",
            "movie",
            "joke",
            "poem",
            "horoscope",
        )
    ):
        return "out_of_scope", None

    # Follow-up question detection anchored on prior shipment context
    is_followup = any(
        phrase in lower
        for phrase in (
            "this shipment",
            "that shipment",
            "its ",
            "why is it",
            "why is this",
            "what about it",
            "what should i do next",
            "next step",
            "next action",
            "current risk",
            "iska ",
            "ye shipment",
            "us shipment",
            "kya kare",
            "agla kadam",
        )
    )

    if any(k in lower for k in ("custody", "handover", "proof of receipt", "pod", "sign-off")):
        return "custody_query", detected_ref

    if any(k in lower for k in ("report", "summary", "summarize", "weekly", "analytics")):
        return "report_query", detected_ref

    if any(
        k in lower
        for k in (
            "finding",
            "mismatch",
            "discrepancy",
            "discrepancies",
            "quantity",
            "weight",
            "r1",
            "r2",
            "r3",
            "r4",
            "r5",
            "r6",
            "r7",
            "r8",
            "r9",
            "r10",
            "certificate",
            "expiry",
            "expired",
            "hs code",
            "chronology",
            "exception",
            "verification",
            "gadbad",
        )
    ):
        return "findings_query", detected_ref

    if any(
        k in lower
        for k in (
            "document",
            "invoice",
            "packing list",
            "bill of lading",
            "lading",
            "waybill",
            "ocr",
            "missing doc",
            "extracted",
        )
    ):
        return "document_query", detected_ref

    if any(
        k in lower
        for k in (
            "freight",
            "overbill",
            "rate card",
            "expense",
            "leakage",
            "detention",
            "demurrage",
            "closure",
            "margin",
            "ar/ap",
            "payable",
            "receivable",
            "financial",
        )
    ):
        return "financial_query", detected_ref

    if any(k in lower for k in ("risk", "high-risk", "high risk", "review score", "critical")):
        return "risk_query", detected_ref

    if any(
        k in lower
        for k in (
            "control tower",
            "route",
            "gps",
            "location",
            "tracking",
            "warehouse",
            "dock",
            "waiting",
            "subcontract",
            "vehicle",
            "driver",
            "transporter",
            "fleet",
            "geofence",
            "deviation",
            "eta",
        )
    ):
        return "logistics_query", detected_ref

    if any(k in lower for k in ("today's", "today", "overview")):
        return "report_query", detected_ref

    if detected_ref or is_followup and has_active_shipment_context:
        return "shipment_query", detected_ref

    if any(
        k in lower
        for k in (
            "shipment",
            "shipments",
            "delay",
            "delayed",
            "late",
            "in transit",
            "delivered",
            "pending",
            "status",
            "cargo",
            "kahan",
        )
    ):
        return "shipment_query", detected_ref

    if len(lower.split()) <= 4 and not is_followup:
        return "general_conversation", None

    return "general_business_question", None


def _build_system_prompt(intent: str, org_name: str, user_name: str) -> str:
    base = (
        "You are AuditFlow AI Copilot, an intelligent, conversational Supply Chain & Logistics Intelligence assistant.\n"
        f"Current user: {user_name} (Organization: {org_name}).\n"
        "Communication rules:\n"
        "- Respond naturally, warmly, and clearly in clean plain text or well-structured Markdown (short paragraphs, bullet lists, bold labels).\n"
        "- NEVER output raw JSON objects, JSON strings like {\"response\": ...}, or code-fenced JSON.\n"
        "- Understand and reply fluently in English, Hindi, or Hinglish matching the user's language.\n"
        "- Ask helpful clarifying questions when user intent is ambiguous.\n"
        "- Distinguish confirmed organizational database facts from recommendations/predictions.\n"
        "- Never present internal risk scores as legal determinations or proof of fraud.\n"
        "- Never invent shipment IDs, documents, findings, dates, or claim live external GPS/carrier feeds that do not exist.\n"
        "- Never expose secrets, API keys, or data from other organizations.\n"
    )
    if intent in NO_DB_INTENTS:
        return (
            base
            + "\nFor this turn, no organizational shipment records were retrieved or attached because the query is conversational, "
            "product-oriented, or conceptual. Answer directly and helpfully as AuditFlow AI Copilot. "
            "If the user later asks about specific shipments, documents, findings, or custody, invite them to ask."
        )
    return (
        base
        + "\nFor this turn, ONLY use the Authorized Organization Context JSON supplied in the user prompt for company-specific facts.\n"
        "- If a list is empty or shows 'No matching records found', state clearly that no matching records were found in the workspace.\n"
        "- Clearly note if any record is marked is_demo_record=true or is_simulated=true.\n"
        "- Structure data answers cleanly: brief headline, Confirmed Facts (bullets with shipment refs & evidence), and Suggested Next Action."
    )


def _shipment_brief(s: Shipment, transporter_name: str | None = None) -> dict[str, Any]:
    today = date.today()
    is_delayed = s.operational_status == OperationalStatus.DELAYED.value or (
        s.expected_delivery_date is not None
        and s.actual_delivery_date is None
        and s.expected_delivery_date < today
        and s.operational_status not in {OperationalStatus.DELIVERED.value, OperationalStatus.CLOSED.value}
    )
    return {
        "shipment_id": s.id,
        "reference_number": s.reference_number,
        "is_demo_record": s.reference_number.upper().startswith("DEMO-LOG-"),
        "operational_status": s.operational_status,
        "verification_status": s.status,
        "is_delayed": is_delayed,
        "customer": s.customer_name or s.importer_name,
        "origin": s.origin_country,
        "destination": s.destination_country,
        "transport_mode": s.transport_mode,
        "transporter": transporter_name,
        "expected_delivery_date": s.expected_delivery_date.isoformat() if s.expected_delivery_date else None,
        "actual_delivery_date": s.actual_delivery_date.isoformat() if s.actual_delivery_date else None,
        "risk_score_indicator": s.risk_score_cached,
    }


def build_grounded_context(
    db: Session,
    org_id: str,
    intent: str,
    question: str,
    *,
    detected_ref: str | None,
    focus_shipment_id: str | None,
) -> tuple[dict[str, Any], list[dict[str, str]], str | None]:
    """Fetch only the relevant organization-scoped DB slice for ORG_DATA_INTENTS."""
    shipments = (
        db.query(Shipment)
        .filter(Shipment.organization_id == org_id, Shipment.is_archived.is_(False))
        .order_by(Shipment.updated_at.desc())
        .all()
    )
    transporters = {
        t.id: t.name
        for t in db.query(Transporter).filter(Transporter.organization_id == org_id).all()
    }
    ship_by_id = {s.id: s for s in shipments}
    ship_by_ref = {s.reference_number.upper(): s for s in shipments}

    resolved_shipment: Shipment | None = None
    if detected_ref:
        resolved_shipment = ship_by_ref.get(detected_ref.upper())
    elif focus_shipment_id:
        resolved_shipment = ship_by_id.get(focus_shipment_id)

    links: list[dict[str, str]] = []
    context: dict[str, Any] = {
        "intent": intent,
        "total_active_shipments": len(shipments),
    }

    if resolved_shipment is not None:
        sid = resolved_shipment.id
        ship_findings = (
            db.query(Finding)
            .filter(Finding.organization_id == org_id, Finding.shipment_id == sid)
            .order_by(Finding.created_at.desc())
            .limit(10)
            .all()
        )
        ship_docs = (
            db.query(Document)
            .filter(Document.organization_id == org_id, Document.shipment_id == sid)
            .all()
        )
        ship_custody = (
            db.query(CustodyHandover)
            .filter(CustodyHandover.organization_id == org_id, CustodyHandover.shipment_id == sid)
            .order_by(CustodyHandover.sequence_no.asc())
            .all()
        )
        ship_events = (
            db.query(ShipmentEvent)
            .filter(ShipmentEvent.organization_id == org_id, ShipmentEvent.shipment_id == sid)
            .order_by(ShipmentEvent.occurred_at.desc())
            .limit(6)
            .all()
        )
        ship_docks = (
            db.query(DockSession)
            .filter(DockSession.organization_id == org_id, DockSession.shipment_id == sid)
            .all()
        )
        latest_loc = (
            db.query(LocationObservation)
            .filter(LocationObservation.organization_id == org_id, LocationObservation.shipment_id == sid)
            .order_by(LocationObservation.observed_at.desc())
            .first()
        )
        context["focused_shipment"] = {
            **_shipment_brief(resolved_shipment, transporters.get(resolved_shipment.transporter_id or "")),
            "documents": [
                {
                    "type": d.document_type,
                    "filename": d.original_filename,
                    "status": d.processing_status,
                }
                for d in ship_docs
            ],
            "open_findings": [
                {
                    "rule": f.rule_code,
                    "severity": f.severity,
                    "status": f.status,
                    "title": f.title,
                    "expected": f.expected_value,
                    "observed": f.observed_value,
                    "suggested_action": f.suggested_action,
                }
                for f in ship_findings
                if f.status in {FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value}
            ],
            "custody_handovers": [
                {
                    "seq": h.sequence_no,
                    "from": h.sender_name,
                    "to": h.receiver_name,
                    "location": h.location_name,
                    "status": h.verification_status,
                    "discrepancy": h.discrepancy_flag,
                    "notes": h.discrepancy_notes,
                }
                for h in ship_custody
            ],
            "recent_events": [
                {
                    "type": e.event_type,
                    "title": e.title,
                    "location": e.location_name,
                    "occurred_at": e.occurred_at.isoformat(),
                }
                for e in ship_events
            ],
            "dock_waiting": [
                {
                    "dock_code": d.dock_code,
                    "waiting_minutes": d.waiting_minutes,
                    "delay_cause": d.delay_cause,
                    "status": d.status,
                }
                for d in ship_docks
            ],
            "latest_location": (
                {
                    "location_name": latest_loc.location_name,
                    "lat": latest_loc.lat,
                    "lng": latest_loc.lng,
                    "deviation_flag": latest_loc.deviation_flag,
                    "is_simulated": latest_loc.is_simulated,
                    "source_type": latest_loc.source_type,
                    "observed_at": latest_loc.observed_at.isoformat(),
                }
                if latest_loc
                else None
            ),
        }
        links.append(
            {
                "label": f"Open {resolved_shipment.reference_number}",
                "href": f"/shipments/{resolved_shipment.id}",
            }
        )

    new_focus_id: str | None = resolved_shipment.id if resolved_shipment else focus_shipment_id
    today = date.today()

    if intent == "shipment_query":
        delayed = [
            _shipment_brief(s, transporters.get(s.transporter_id or ""))
            for s in shipments
            if s.operational_status == OperationalStatus.DELAYED.value
            or (
                s.expected_delivery_date is not None
                and s.actual_delivery_date is None
                and s.expected_delivery_date < today
                and s.operational_status not in {OperationalStatus.DELIVERED.value, OperationalStatus.CLOSED.value}
            )
        ]
        context["delayed_shipments"] = delayed[:15]
        context["recent_shipments"] = [
            _shipment_brief(s, transporters.get(s.transporter_id or "")) for s in shipments[:10]
        ]
        if not delayed and "delay" in question.lower():
            context["query_result_note"] = "No matching delayed shipments found."
        if delayed and new_focus_id is None:
            new_focus_id = delayed[0]["shipment_id"]
        elif shipments and new_focus_id is None:
            new_focus_id = shipments[0].id
        links.append({"label": "View Shipments", "href": "/shipments"})

    elif intent in {"findings_query", "document_query"}:
        open_findings = (
            db.query(Finding)
            .filter(
                Finding.organization_id == org_id,
                Finding.status.in_(
                    [FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value]
                ),
            )
            .order_by(Finding.created_at.desc())
            .limit(20)
            .all()
        )
        lower_q = question.lower()
        if "quantity" in lower_q or "weight" in lower_q or "mismatch" in lower_q:
            filtered = [f for f in open_findings if f.rule_code in {"R3", "R4"}]
        elif "certificate" in lower_q or "expiry" in lower_q:
            filtered = [f for f in open_findings if f.rule_code == "R5"]
        elif "missing" in lower_q and intent == "document_query":
            filtered = [f for f in open_findings if f.rule_code == "R1"]
        else:
            filtered = open_findings

        context["matching_findings"] = [
            {
                "shipment_reference": ship_by_id[f.shipment_id].reference_number
                if f.shipment_id in ship_by_id
                else f.shipment_id[:8],
                "rule": f.rule_code,
                "severity": f.severity,
                "status": f.status,
                "title": f.title,
                "expected": f.expected_value,
                "observed": f.observed_value,
                "explanation": f.explanation,
                "suggested_action": f.suggested_action,
            }
            for f in filtered[:15]
        ]
        if intent == "document_query":
            docs = (
                db.query(Document)
                .filter(Document.organization_id == org_id)
                .order_by(Document.created_at.desc())
                .limit(20)
                .all()
            )
            context["recent_documents"] = [
                {
                    "shipment_reference": ship_by_id[d.shipment_id].reference_number
                    if d.shipment_id in ship_by_id
                    else d.shipment_id[:8],
                    "document_type": d.document_type,
                    "filename": d.original_filename,
                    "processing_status": d.processing_status,
                }
                for d in docs
            ]
        if not filtered:
            context["query_result_note"] = "No matching findings found."
        elif new_focus_id is None:
            new_focus_id = filtered[0].shipment_id
        links.append({"label": "Open Findings Workspace", "href": "/findings"})

    elif intent == "custody_query":
        gap_count = count_org_custody_gaps(db, org_id)
        handovers = (
            db.query(CustodyHandover)
            .filter(CustodyHandover.organization_id == org_id)
            .order_by(CustodyHandover.handed_over_at.desc())
            .limit(20)
            .all()
        )
        anomalies = [
            h
            for h in handovers
            if h.discrepancy_flag or h.verification_status in {"pending_proof", "disputed"}
        ]
        context["custody_gap_count"] = gap_count
        context["custody_anomalies"] = [
            {
                "shipment_reference": ship_by_id[h.shipment_id].reference_number
                if h.shipment_id in ship_by_id
                else h.shipment_id[:8],
                "sequence": h.sequence_no,
                "sender": h.sender_name,
                "receiver": h.receiver_name,
                "location": h.location_name,
                "verification_status": h.verification_status,
                "discrepancy_flag": h.discrepancy_flag,
                "notes": h.discrepancy_notes,
            }
            for h in anomalies[:12]
        ]
        if not anomalies:
            context["query_result_note"] = "No matching custody anomalies found."
        elif new_focus_id is None:
            new_focus_id = anomalies[0].shipment_id
        links.append({"label": "Open Chain of Custody", "href": "/custody"})

    elif intent == "risk_query":
        high_risk = [
            _shipment_brief(s, transporters.get(s.transporter_id or ""))
            for s in shipments
            if (s.risk_score_cached is not None and s.risk_score_cached >= 60.0)
        ]
        high_risk.sort(key=lambda x: x.get("risk_score_indicator") or 0, reverse=True)
        context["high_risk_shipments"] = high_risk[:12]
        context["note"] = "Risk scores are internal review-priority indicators, not legal determinations."
        if not high_risk:
            context["query_result_note"] = "No matching high-risk shipments found."
        elif new_focus_id is None:
            new_focus_id = high_risk[0]["shipment_id"]
        links.append({"label": "Open Shipments", "href": "/shipments"})

    elif intent == "logistics_query":
        routes = (
            db.query(Route)
            .filter(Route.organization_id == org_id, Route.is_active.is_(True))
            .order_by(Route.created_at.desc())
            .limit(10)
            .all()
        )
        docks = (
            db.query(DockSession)
            .filter(DockSession.organization_id == org_id)
            .order_by(DockSession.created_at.desc())
            .limit(10)
            .all()
        )
        subcontracts = (
            db.query(SubcontractAssignment)
            .filter(SubcontractAssignment.organization_id == org_id)
            .order_by(SubcontractAssignment.created_at.desc())
            .limit(10)
            .all()
        )
        deviations = (
            db.query(LocationObservation)
            .filter(LocationObservation.organization_id == org_id, LocationObservation.deviation_flag.is_(True))
            .order_by(LocationObservation.observed_at.desc())
            .limit(10)
            .all()
        )
        context["active_routes"] = [
            {
                "name": r.name,
                "distance_km": r.total_distance_km,
                "estimated_duration_min": r.estimated_duration_min,
                "strategy": r.optimization_strategy,
                "provider": r.provider_used,
            }
            for r in routes
        ]
        context["dock_sessions"] = [
            {
                "shipment_reference": ship_by_id[d.shipment_id].reference_number
                if d.shipment_id in ship_by_id
                else d.shipment_id[:8],
                "dock_code": d.dock_code,
                "waiting_minutes": d.waiting_minutes,
                "delay_cause": d.delay_cause,
                "status": d.status,
            }
            for d in docks
        ]
        context["unauthorized_subcontracts"] = sum(1 for sc in subcontracts if sc.unauthorized_flag)
        context["route_deviations"] = [
            {
                "shipment_reference": ship_by_id[loc.shipment_id].reference_number
                if loc.shipment_id in ship_by_id
                else loc.shipment_id[:8],
                "location": loc.location_name,
                "deviation_km": loc.deviation_km,
                "is_simulated": loc.is_simulated,
            }
            for loc in deviations
        ]
        links.append({"label": "Open Control Tower", "href": "/control-tower"})

    elif intent == "report_query":
        open_count = (
            db.query(Finding)
            .filter(
                Finding.organization_id == org_id,
                Finding.status.in_(
                    [FindingStatus.OPEN.value, FindingStatus.IN_REVIEW.value, FindingStatus.REOPENED.value]
                ),
            )
            .count()
        )
        delayed_count = sum(1 for s in shipments if _shipment_brief(s)["is_delayed"])
        context["summary"] = {
            "total_shipments": len(shipments),
            "delayed_shipments": delayed_count,
            "open_findings": open_count,
            "custody_gaps": count_org_custody_gaps(db, org_id),
            "financial_overview": build_financial_overview(db, org_id),
            "open_cargo_incidents": db.query(CargoIncident)
            .filter(CargoIncident.organization_id == org_id, CargoIncident.status != "resolved")
            .count(),
            "telemetry_excursions": db.query(TelemetryRecord)
            .filter(TelemetryRecord.organization_id == org_id, TelemetryRecord.excursion_flag.is_(True))
            .count(),
            "carbon_records": db.query(CarbonEmissionRecord)
            .filter(CarbonEmissionRecord.organization_id == org_id)
            .count(),
        }
        links.append({"label": "View Reports", "href": "/reports"})

    elif intent == "financial_query":
        overview = build_financial_overview(db, org_id)
        invs = (
            db.query(FreightInvoice)
            .filter(FreightInvoice.organization_id == org_id)
            .order_by(FreightInvoice.created_at.desc())
            .limit(12)
            .all()
        )
        exps = (
            db.query(ExpenseTransaction)
            .filter(ExpenseTransaction.organization_id == org_id, ExpenseTransaction.leakage_flag.is_(True))
            .order_by(ExpenseTransaction.created_at.desc())
            .limit(10)
            .all()
        )
        closures = (
            db.query(ShipmentFinancialClosure)
            .filter(
                ShipmentFinancialClosure.organization_id == org_id,
                ShipmentFinancialClosure.closure_status != "closed",
            )
            .limit(10)
            .all()
        )
        context["financial_overview"] = overview
        context["freight_invoices"] = [
            {
                "shipment_reference": ship_by_id[i.shipment_id].reference_number
                if i.shipment_id in ship_by_id
                else i.shipment_id[:8],
                "invoice_number": i.invoice_number,
                "billed": i.total_billed_amount,
                "expected": i.expected_amount,
                "variance": i.variance_amount,
                "audit_status": i.audit_status,
            }
            for i in invs
        ]
        context["flagged_expenses"] = [
            {
                "shipment_reference": ship_by_id[e.shipment_id].reference_number
                if e.shipment_id in ship_by_id
                else e.shipment_id[:8],
                "category": e.category,
                "expected": e.expected_amount,
                "actual": e.actual_amount,
                "reason": e.leakage_reason,
            }
            for e in exps
        ]
        context["open_financial_closures"] = [
            {
                "shipment_reference": ship_by_id[c.shipment_id].reference_number
                if c.shipment_id in ship_by_id
                else c.shipment_id[:8],
                "closure_status": c.closure_status,
                "net_margin": c.net_margin_amount,
            }
            for c in closures
        ]
        if not invs and not exps:
            context["query_result_note"] = "No freight invoices or flagged expenses found."
        links.append({"label": "Open Freight Audit", "href": "/freight-audit"})
        links.append({"label": "Open Financial Closure", "href": "/financial-closure"})

    return context, links, new_focus_id


def _build_deterministic_fallback(
    intent: str,
    context: dict[str, Any] | None,
    *,
    ai_unavailable_reason: str | None,
) -> str:
    """Grounded plain-text/Markdown fallback when AI is disabled or OpenRouter is unavailable."""
    if intent == "greeting":
        base = "Hello! I'm **AuditFlow AI Copilot**. How can I help you with your shipments, documents, verification findings, chain of custody, or logistics workflows today?"
    elif intent == "general_conversation":
        base = "I'm doing well and ready to assist! Ask me about delayed shipments, R1–R10 verification findings, custody handovers, routes, or logistics concepts anytime."
    elif intent == "product_help":
        base = (
            "**AuditFlow AI** is a Unified Supply Chain & Logistics Intelligence Platform connecting documents, shipments, transport, warehouses, custody, and verification.\n\n"
            "- **Document Intelligence:** Extracts and normalizes invoices, packing lists, bills of lading, and certificates.\n"
            "- **R1–R10 Verification:** Deterministic cross-document rules for completeness, origin, quantities, weights, HS codes, parties, containers, and dates.\n"
            "- **Control Tower & Routing:** Monitors delays, custody handovers, dock waiting time, and route planning."
        )
    elif intent == "general_business_question":
        base = "I can explain trade and logistics concepts in detail when OpenRouter AI is connected."
    elif intent == "out_of_scope":
        base = "I'm specialized in supply chain, logistics operations, trade compliance, and your AuditFlow AI workspace. Let me know how I can help with your shipments or logistics questions!"
    else:
        # Org data intent — keep "Confirmed records:" prefix for deterministic tests & clarity
        lines: list[str] = ["Confirmed records:"]
        ctx = context or {}
        focused = ctx.get("focused_shipment")
        if isinstance(focused, dict):
            lines.append(
                f"- **{focused['reference_number']}**: operational status `{focused['operational_status']}`, "
                f"verification `{focused['verification_status']}`, ETA `{focused.get('expected_delivery_date') or 'unset'}`, "
                f"risk indicator `{focused.get('risk_score_indicator') or 'N/A'}`."
            )
            open_f = focused.get("open_findings") or []
            if open_f:
                lines.append(f"- Open findings on {focused['reference_number']}: " + "; ".join(f"{x['rule']} ({x['title']})" for x in open_f[:3]))
            handovers = focused.get("custody_handovers") or []
            if handovers:
                lines.append(f"- Custody handovers recorded: {len(handovers)}.")
        delayed = ctx.get("delayed_shipments") or []
        if delayed:
            lines.append(
                f"- {len(delayed)} delayed shipment(s): "
                + ", ".join(f"{d['reference_number']} (ETA {d.get('expected_delivery_date') or 'unset'})" for d in delayed[:5])
                + "."
            )
        findings = ctx.get("matching_findings") or []
        if findings:
            lines.append(
                f"- {len(findings)} matching finding(s): "
                + "; ".join(f"{f['shipment_reference']} [{f['rule']}/{f['severity']}]: {f['title']}" for f in findings[:4])
                + "."
            )
        anomalies = ctx.get("custody_anomalies") or []
        if anomalies:
            lines.append(
                f"- {len(anomalies)} custody anomaly record(s): "
                + ", ".join(f"{a['shipment_reference']} seq #{a['sequence']} ({a['verification_status']})" for a in anomalies[:4])
                + "."
            )
        high_risk = ctx.get("high_risk_shipments") or []
        if high_risk:
            lines.append(
                f"- {len(high_risk)} high-risk review shipment(s): "
                + ", ".join(f"{h['reference_number']} (score {h['risk_score_indicator']})" for h in high_risk[:4])
                + "."
            )
        freight_invs = ctx.get("freight_invoices") or []
        if freight_invs:
            lines.append(
                f"- {len(freight_invs)} freight invoice(s): "
                + ", ".join(
                    f"{i['invoice_number']} on {i['shipment_reference']} ({i['audit_status']}, billed {i['billed']} vs expected {i['expected']})"
                    for i in freight_invs[:4]
                )
                + "."
            )
        flagged_exps = ctx.get("flagged_expenses") or []
        if flagged_exps:
            lines.append(
                f"- {len(flagged_exps)} flagged expense leakage item(s): "
                + "; ".join(
                    f"{e['shipment_reference']} [{e['category']}]: {e['reason']}"
                    for e in flagged_exps[:4]
                )
                + "."
            )
        if len(lines) == 1:
            note = ctx.get("query_result_note") or "No matching records found in your organization workspace."
            lines.append(f"- {note} (Total active shipments: {ctx.get('total_active_shipments', 0)}).")
        lines.append("\n**Suggested next step:** Review the linked workspace records above for supporting document and event evidence.")
        base = "\n".join(lines)

    if ai_unavailable_reason:
        return f"{base}\n\n> **AI Assistant Notice:** {ai_unavailable_reason} Showing grounded workspace status instead."
    return base


def _derive_title(question: str) -> str:
    clean = " ".join(question.strip().split())
    return clean[:72] + ("..." if len(clean) > 72 else "")


def run_copilot_turn(
    db: Session,
    *,
    org: Organization,
    user: User,
    question: str,
    conversation_id: str | None = None,
    shipment_id: str | None = None,
    page_context: str | None = None,
) -> dict[str, Any]:
    """Execute one conversational Copilot turn with intent routing, memory, OpenRouter call, and auditing."""
    settings = get_settings()

    conversation: AIConversation | None = None
    if conversation_id:
        conversation = (
            db.query(AIConversation)
            .filter(
                AIConversation.id == conversation_id,
                AIConversation.organization_id == org.id,
                AIConversation.user_id == user.id,
            )
            .first()
        )
    if conversation is None:
        conversation = AIConversation(
            organization_id=org.id,
            user_id=user.id,
            title=_derive_title(question),
            context_shipment_id=shipment_id,
        )
        db.add(conversation)
        db.flush()

    effective_focus_shipment_id = shipment_id or conversation.context_shipment_id
    intent, detected_ref = classify_intent(
        question,
        has_active_shipment_context=bool(effective_focus_shipment_id),
    )

    prior_messages = (
        db.query(AIMessage)
        .filter(
            AIMessage.conversation_id == conversation.id,
            AIMessage.organization_id == org.id,
        )
        .order_by(AIMessage.created_at.desc())
        .limit(10)
        .all()
    )
    prior_messages = list(reversed(prior_messages))

    context: dict[str, Any] | None = None
    links: list[dict[str, str]] = []
    new_focus_shipment_id = effective_focus_shipment_id

    if intent in ORG_DATA_INTENTS:
        context, links, new_focus_shipment_id = build_grounded_context(
            db,
            org.id,
            intent,
            question,
            detected_ref=detected_ref,
            focus_shipment_id=effective_focus_shipment_id,
        )
    elif intent == "product_help":
        links = [
            {"label": "View Shipments", "href": "/shipments"},
            {"label": "Open Control Tower", "href": "/control-tower"},
        ]

    # Decide OpenRouter / AI eligibility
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
    provider = get_ai_provider(
        configured_provider,
        authorized=org.ai_processing_authorized,
    )

    ai_status = "deterministic"
    ai_error: str | None = None
    model_used: str | None = None
    token_usage: dict[str, Any] | None = None
    mode = "deterministic_grounded"
    answer: str

    system_prompt = _build_system_prompt(intent, org.name, user.full_name)
    history_payload = [
        {"role": m.role, "content": m.content}
        for m in prior_messages
        if m.role in {"user", "assistant"}
    ]

    if intent in NO_DB_INTENTS:
        user_turn_prompt = question
    else:
        context_block = json.dumps(context, default=str)
        page_hint = f"\nCurrent UI page context: {page_context}" if page_context else ""
        user_turn_prompt = (
            f"User Question: {question}{page_hint}\n\n"
            f"Authorized Organization Context (use ONLY these records for company facts):\n{context_block}"
        )

    messages_for_model = [
        {"role": "system", "content": system_prompt},
        *history_payload,
        {"role": "user", "content": user_turn_prompt},
    ]

    if configured_provider == "openrouter" and org.ai_processing_authorized and hasattr(provider, "chat_with_history"):
        res: CopilotCompletionResult = provider.chat_with_history(messages_for_model)
        if res.status == "ok" and res.content:
            answer = res.content
            ai_status = "ok"
            model_used = res.model_name or settings.OPENROUTER_MODEL
            mode = f"openrouter:{model_used}"
            token_usage = res.usage
        else:
            ai_status = "unavailable"
            ai_error = res.error_message or "OpenRouter AI is unavailable."
            mode = "deterministic_grounded" if intent in ORG_DATA_INTENTS else "assistant_unavailable"
            answer = _build_deterministic_fallback(intent, context, ai_unavailable_reason=ai_error)
    else:
        if configured_provider == "openrouter" and not org.ai_processing_authorized:
            ai_status = "unavailable"
            ai_error = "AI processing is not authorized in Organization Settings."
            mode = "deterministic_grounded" if intent in ORG_DATA_INTENTS else "assistant_unavailable"
        answer = _build_deterministic_fallback(
            intent,
            context,
            ai_unavailable_reason=ai_error,
        )

    # Persist conversation turn
    user_msg = AIMessage(
        organization_id=org.id,
        conversation_id=conversation.id,
        role="user",
        content=question,
        intent=intent,
    )
    assistant_msg = AIMessage(
        organization_id=org.id,
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        intent=intent,
        mode=mode,
        ai_status=ai_status,
        links_json=links,
        token_usage_json=token_usage,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    conversation.last_intent = intent
    if new_focus_shipment_id:
        conversation.context_shipment_id = new_focus_shipment_id
    conversation.updated_at = datetime.now(UTC)

    record_audit_event(
        db,
        action="copilot.queried",
        entity_type="ai_conversation",
        entity_id=conversation.id,
        organization_id=org.id,
        user_id=user.id,
        after_state={
            "intent": intent,
            "ai_status": ai_status,
            "mode": mode,
            "used_org_db": intent in ORG_DATA_INTENTS,
            "context_shipment_id": conversation.context_shipment_id,
        },
    )
    db.commit()

    return {
        "conversation_id": conversation.id,
        "answer": answer,
        "intent": intent,
        "mode": mode,
        "ai_status": ai_status,
        "ai_error": ai_error,
        "model_used": model_used,
        "token_usage": token_usage,
        "ai_authorized": org.ai_processing_authorized,
        "configured_provider": configured_provider,
        "context_shipment_id": conversation.context_shipment_id,
        "links": links,
    }
