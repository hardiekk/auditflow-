import hashlib
import hmac
import time
from datetime import UTC, datetime

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.document import Document
from app.models.ecosystem_stage5 import (
    CarbonEmissionRecord,
    FreightListing,
    FreightQuote,
    IntegrationConnector,
    IntegrationLog,
    MarketplaceBooking,
    PartnerConnection,
    ReturnShipment,
    SharedShipmentAccess,
)
from app.models.financial import (
    ExpenseTransaction,
    FreightInvoice,
    ShipmentFinancialClosure,
)
from app.models.fleet_routing import (
    DockSession,
    LocationObservation,
    Route,
    TransportLeg,
)
from app.models.intelligence_stage4 import (
    CargoIncident,
    CargoInspection,
    RiskAssessment,
    TelemetryRecord,
)
from app.models.operations import CustodyHandover, ShipmentEvent
from app.models.shipment import Shipment
from app.models.verification import Finding, VerificationRun
from app.services.audit import record_audit_event

router = APIRouter(tags=["Stage 5 Ecosystem & Digital Twin"])

# Documented GLEC Framework v3.0 / DEFRA default kg CO2e per tonne-km factors
_CARBON_FACTORS_KG_PER_TKM: dict[str, float] = {
    "air": 0.602,
    "road": 0.062,
    "rail": 0.022,
    "sea": 0.016,
    "multimodal": 0.045,
}
_CARBON_ALT_MODE: dict[str, str] = {
    "air": "sea",
    "road": "rail",
    "multimodal": "sea",
    "rail": "sea",
    "sea": "sea",
}


class PartnerCreate(BaseModel):
    partner_org_name: str = Field(min_length=2, max_length=200)
    partner_type: str = "carrier"
    contact_email: str = Field(min_length=5, max_length=255)
    access_scope: str = "milestones_only"


class ShareShipmentPayload(BaseModel):
    partner_id: str
    shipment_id: str
    shared_fields_scope: str = "milestones_only"
    notes: str | None = None


class ListingCreate(BaseModel):
    shipment_id: str | None = None
    title: str = Field(min_length=2, max_length=200)
    origin: str = Field(min_length=2, max_length=160)
    destination: str = Field(min_length=2, max_length=160)
    transport_mode: str = "road"
    weight_kg: float = Field(ge=0.0)
    volume_cbm: float = 0.0
    target_budget: float | None = None
    currency: str = "USD"


class QuoteCreate(BaseModel):
    transporter_name: str = Field(min_length=2, max_length=200)
    quoted_amount: float = Field(ge=0.0)
    currency: str = "USD"
    transit_days: int = Field(ge=1, default=3)
    notes: str | None = None


class CarbonCalculatePayload(BaseModel):
    shipment_id: str
    distance_km: float | None = None
    weight_tonnes: float | None = None
    transport_mode: str | None = None


class ReturnCreate(BaseModel):
    original_shipment_id: str
    rma_number: str = Field(min_length=2, max_length=80)
    reason: str = "damaged_cargo"
    reverse_freight_cost: float = 0.0
    refund_amount: float = 0.0
    notes: str | None = None


class ReturnUpdatePayload(BaseModel):
    status: str = Field(pattern="^(authorized|pickup_scheduled|in_transit|inspected|closed)$")
    condition_grade: str | None = None
    restocking_outcome: str | None = None
    refund_amount: float | None = None
    notes: str | None = None


class ConnectorUpsertPayload(BaseModel):
    provider_key: str = Field(min_length=2, max_length=60)
    display_name: str = Field(min_length=2, max_length=160)
    category: str = "telematics"
    endpoint_url: str | None = None
    auth_type: str = "api_key"
    webhook_secret: str | None = None
    api_token: str | None = None
    sandbox_mode: bool = True
    is_configured: bool = False


@router.get("/collaborative-freight/overview")
def collaborative_freight_overview(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    partners = (
        db.query(PartnerConnection)
        .filter(PartnerConnection.organization_id == ctx.organization.id)
        .order_by(PartnerConnection.created_at.desc())
        .all()
    )
    shares = (
        db.query(SharedShipmentAccess)
        .filter(SharedShipmentAccess.organization_id == ctx.organization.id)
        .order_by(SharedShipmentAccess.created_at.desc())
        .all()
    )
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    p_names = {p.id: p.partner_org_name for p in partners}
    return {
        "partners": partners,
        "shared_shipments": [
            {
                "id": sh.id,
                "partner_id": sh.partner_id,
                "partner_name": p_names.get(sh.partner_id, sh.partner_id[:8]),
                "shipment_id": sh.shipment_id,
                "shipment_reference": ships.get(sh.shipment_id, sh.shipment_id[:8]),
                "shared_fields_scope": sh.shared_fields_scope,
                "notes": sh.notes,
                "created_at": sh.created_at,
            }
            for sh in shares
        ],
    }


@router.post("/collaborative-freight/partners", status_code=201)
def create_partner_connection(
    payload: PartnerCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    p = PartnerConnection(
        organization_id=ctx.organization.id,
        partner_org_name=payload.partner_org_name.strip(),
        partner_type=payload.partner_type,
        contact_email=payload.contact_email.strip().lower(),
        access_scope=payload.access_scope,
    )
    db.add(p)
    db.flush()
    record_audit_event(
        db,
        action="partner.connected",
        entity_type="partner_connection",
        entity_id=p.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(p)
    return p


@router.post("/collaborative-freight/shares", status_code=201)
def share_shipment_with_partner(
    payload: ShareShipmentPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    partner = (
        db.query(PartnerConnection)
        .filter(
            PartnerConnection.id == payload.partner_id,
            PartnerConnection.organization_id == ctx.organization.id,
        )
        .first()
    )
    shipment = (
        db.query(Shipment)
        .filter(
            Shipment.id == payload.shipment_id,
            Shipment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not partner or not shipment:
        raise HTTPException(status_code=404, detail="Partner or shipment not found.")

    existing = (
        db.query(SharedShipmentAccess)
        .filter(
            SharedShipmentAccess.organization_id == ctx.organization.id,
            SharedShipmentAccess.partner_id == partner.id,
            SharedShipmentAccess.shipment_id == shipment.id,
        )
        .first()
    )
    if existing:
        existing.shared_fields_scope = payload.shared_fields_scope
        existing.notes = payload.notes
        share = existing
    else:
        share = SharedShipmentAccess(
            organization_id=ctx.organization.id,
            partner_id=partner.id,
            shipment_id=shipment.id,
            shared_fields_scope=payload.shared_fields_scope,
            notes=payload.notes,
            shared_by_id=ctx.user.id,
        )
        db.add(share)
    record_audit_event(
        db,
        action="shipment.shared_with_partner",
        entity_type="shared_shipment_access",
        entity_id=shipment.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"partner": partner.partner_org_name, "scope": payload.shared_fields_scope},
    )
    db.commit()
    db.refresh(share)
    return share


@router.get("/marketplace/listings")
def list_marketplace(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    listings = (
        db.query(FreightListing)
        .filter(FreightListing.organization_id == ctx.organization.id)
        .order_by(FreightListing.created_at.desc())
        .all()
    )
    quotes = (
        db.query(FreightQuote)
        .filter(FreightQuote.organization_id == ctx.organization.id)
        .order_by(FreightQuote.quoted_amount.asc())
        .all()
    )
    bookings = (
        db.query(MarketplaceBooking)
        .filter(MarketplaceBooking.organization_id == ctx.organization.id)
        .order_by(MarketplaceBooking.created_at.desc())
        .all()
    )
    quotes_by_listing: dict[str, list] = {}
    for q in quotes:
        quotes_by_listing.setdefault(q.listing_id, []).append(q)
    return {
        "listings": [
            {
                "id": lst.id,
                "shipment_id": lst.shipment_id,
                "title": lst.title,
                "origin": lst.origin,
                "destination": lst.destination,
                "transport_mode": lst.transport_mode,
                "weight_kg": lst.weight_kg,
                "target_budget": lst.target_budget,
                "currency": lst.currency,
                "status": lst.status,
                "quotes": quotes_by_listing.get(lst.id, []),
            }
            for lst in listings
        ],
        "bookings": bookings,
    }


@router.post("/marketplace/listings", status_code=201)
def create_listing(
    payload: ListingCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    lst = FreightListing(
        organization_id=ctx.organization.id,
        shipment_id=payload.shipment_id,
        title=payload.title.strip(),
        origin=payload.origin.strip(),
        destination=payload.destination.strip(),
        transport_mode=payload.transport_mode,
        weight_kg=payload.weight_kg,
        volume_cbm=payload.volume_cbm,
        target_budget=payload.target_budget,
        currency=payload.currency.upper(),
    )
    db.add(lst)
    db.commit()
    db.refresh(lst)
    return lst


@router.post("/marketplace/listings/{listing_id}/quotes", status_code=201)
def submit_quote(
    listing_id: str,
    payload: QuoteCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    lst = (
        db.query(FreightListing)
        .filter(
            FreightListing.id == listing_id,
            FreightListing.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not lst:
        raise HTTPException(status_code=404, detail="Marketplace listing not found.")
    q = FreightQuote(
        organization_id=ctx.organization.id,
        listing_id=lst.id,
        transporter_name=payload.transporter_name.strip(),
        quoted_amount=payload.quoted_amount,
        currency=payload.currency.upper(),
        transit_days=payload.transit_days,
        notes=payload.notes,
    )
    if lst.status == "open":
        lst.status = "quoted"
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


@router.post("/marketplace/quotes/{quote_id}/book", status_code=201)
def book_quote(
    quote_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    q = (
        db.query(FreightQuote)
        .filter(FreightQuote.id == quote_id, FreightQuote.organization_id == ctx.organization.id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=404, detail="Quote not found.")
    lst = db.get(FreightListing, q.listing_id)
    if not lst or lst.organization_id != ctx.organization.id:
        raise HTTPException(status_code=404, detail="Listing not found.")

    q.status = "accepted"
    lst.status = "booked"
    booking = MarketplaceBooking(
        organization_id=ctx.organization.id,
        listing_id=lst.id,
        quote_id=q.id,
        carrier_name=q.transporter_name,
        agreed_amount=q.quoted_amount,
        currency=q.currency,
        approved_by_id=ctx.user.id,
    )
    db.add(booking)
    record_audit_event(
        db,
        action="marketplace.booking_confirmed",
        entity_type="marketplace_booking",
        entity_id=lst.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        after_state={"carrier": q.transporter_name, "amount": q.quoted_amount},
    )
    db.commit()
    db.refresh(booking)
    return booking


@router.get("/sustainability/carbon")
def list_carbon_records(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    records = (
        db.query(CarbonEmissionRecord)
        .filter(CarbonEmissionRecord.organization_id == ctx.organization.id)
        .order_by(CarbonEmissionRecord.created_at.desc())
        .all()
    )
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    total_co2e = round(sum(r.estimated_co2e_kg for r in records), 2)
    potential_savings = round(
        sum(
            max(0.0, r.estimated_co2e_kg - (r.alternative_co2e_kg or r.estimated_co2e_kg))
            for r in records
        ),
        2,
    )
    return {
        "total_estimated_co2e_kg": total_co2e,
        "potential_mode_shift_savings_kg": potential_savings,
        "records": [
            {
                "id": r.id,
                "shipment_id": r.shipment_id,
                "shipment_reference": ships.get(r.shipment_id, r.shipment_id[:8]),
                "transport_mode": r.transport_mode,
                "distance_km": r.distance_km,
                "weight_tonnes": r.weight_tonnes,
                "emission_factor_kg_per_tkm": r.emission_factor_kg_per_tkm,
                "emission_factor_source": r.emission_factor_source,
                "estimated_co2e_kg": r.estimated_co2e_kg,
                "lower_emission_alternative_mode": r.lower_emission_alternative_mode,
                "alternative_co2e_kg": r.alternative_co2e_kg,
                "assumptions_text": r.assumptions_text,
            }
            for r in records
        ],
    }


@router.post("/sustainability/carbon/calculate", status_code=201)
def calculate_shipment_carbon(
    payload: CarbonCalculatePayload,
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

    route = (
        db.query(Route)
        .filter(Route.organization_id == ctx.organization.id, Route.shipment_id == shipment.id)
        .order_by(Route.created_at.desc())
        .first()
    )
    distance_km = float(payload.distance_km or (route.total_distance_km if route else 500.0))
    weight_tonnes = float(
        payload.weight_tonnes
        or (float(shipment.gross_weight_kg) / 1000.0 if shipment.gross_weight_kg else 1.0)
    )
    mode = (payload.transport_mode or shipment.transport_mode or "road").lower()
    factor = _CARBON_FACTORS_KG_PER_TKM.get(mode, 0.062)
    est_co2e = round(distance_km * weight_tonnes * factor, 2)

    alt_mode = _CARBON_ALT_MODE.get(mode, "sea")
    alt_factor = _CARBON_FACTORS_KG_PER_TKM.get(alt_mode, factor)
    alt_co2e = round(distance_km * weight_tonnes * alt_factor, 2)

    assumptions = (
        f"Estimated using documented GLEC v3.0 / DEFRA default factor ({factor} kg CO2e/tonne-km for {mode}). "
        f"Distance={distance_km:.1f} km ({'planned route' if route and payload.distance_km is None else 'user input'}), "
        f"Weight={weight_tonnes:.3f} t. Represents modeled estimate, not metered tailpipe telemetry."
    )

    rec = CarbonEmissionRecord(
        organization_id=ctx.organization.id,
        shipment_id=shipment.id,
        transport_mode=mode,
        distance_km=distance_km,
        weight_tonnes=weight_tonnes,
        emission_factor_kg_per_tkm=factor,
        estimated_co2e_kg=est_co2e,
        lower_emission_alternative_mode=alt_mode,
        alternative_co2e_kg=alt_co2e,
        assumptions_text=assumptions,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/reverse-logistics/returns")
def list_returns(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ReturnShipment)
        .filter(ReturnShipment.organization_id == ctx.organization.id)
        .order_by(ReturnShipment.created_at.desc())
        .all()
    )
    ships = {
        s.id: s.reference_number
        for s in db.query(Shipment).filter(Shipment.organization_id == ctx.organization.id).all()
    }
    return [
        {
            "id": r.id,
            "original_shipment_id": r.original_shipment_id,
            "shipment_reference": ships.get(r.original_shipment_id, r.original_shipment_id[:8]),
            "rma_number": r.rma_number,
            "reason": r.reason,
            "condition_grade": r.condition_grade,
            "restocking_outcome": r.restocking_outcome,
            "refund_amount": r.refund_amount,
            "reverse_freight_cost": r.reverse_freight_cost,
            "currency": r.currency,
            "status": r.status,
            "notes": r.notes,
        }
        for r in rows
    ]


@router.post("/reverse-logistics/returns", status_code=201)
def create_return_shipment(
    payload: ReturnCreate,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    sh = (
        db.query(Shipment)
        .filter(
            Shipment.id == payload.original_shipment_id,
            Shipment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not sh:
        raise HTTPException(status_code=404, detail="Original shipment not found.")
    ret = ReturnShipment(
        organization_id=ctx.organization.id,
        original_shipment_id=sh.id,
        rma_number=payload.rma_number.strip().upper(),
        reason=payload.reason,
        reverse_freight_cost=payload.reverse_freight_cost,
        refund_amount=payload.refund_amount,
        currency=sh.currency,
        notes=payload.notes,
    )
    db.add(ret)
    db.flush()
    record_audit_event(
        db,
        action="reverse_logistics.return_created",
        entity_type="return_shipment",
        entity_id=ret.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
    )
    db.commit()
    db.refresh(ret)
    return ret


@router.patch("/reverse-logistics/returns/{return_id}")
def update_return_shipment(
    return_id: str,
    payload: ReturnUpdatePayload,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    ret = (
        db.query(ReturnShipment)
        .filter(
            ReturnShipment.id == return_id,
            ReturnShipment.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ret:
        raise HTTPException(status_code=404, detail="Return shipment not found.")
    ret.status = payload.status
    if payload.condition_grade is not None:
        ret.condition_grade = payload.condition_grade
    if payload.restocking_outcome is not None:
        ret.restocking_outcome = payload.restocking_outcome
    if payload.refund_amount is not None:
        ret.refund_amount = payload.refund_amount
    if payload.notes is not None:
        ret.notes = payload.notes
    db.commit()
    db.refresh(ret)
    return ret


@router.get("/shipments/{shipment_id}/twin")
def get_digital_shipment_twin(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    """Unified immutable Digital Shipment Twin connecting docs, transport, GPS, custody, IoT, findings & financials."""
    org_id = ctx.organization.id
    sh = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    if not sh:
        raise HTTPException(status_code=404, detail="Shipment not found.")

    return {
        "shipment": sh,
        "documents": db.query(Document).filter(Document.organization_id == org_id, Document.shipment_id == sh.id).all(),
        "verification_runs": db.query(VerificationRun).filter(VerificationRun.organization_id == org_id, VerificationRun.shipment_id == sh.id).order_by(VerificationRun.run_number.desc()).all(),
        "findings": db.query(Finding).filter(Finding.organization_id == org_id, Finding.shipment_id == sh.id).all(),
        "events": db.query(ShipmentEvent).filter(ShipmentEvent.organization_id == org_id, ShipmentEvent.shipment_id == sh.id).order_by(ShipmentEvent.occurred_at.asc()).all(),
        "custody_handovers": db.query(CustodyHandover).filter(CustodyHandover.organization_id == org_id, CustodyHandover.shipment_id == sh.id).order_by(CustodyHandover.sequence_no.asc()).all(),
        "transport_legs": db.query(TransportLeg).filter(TransportLeg.organization_id == org_id, TransportLeg.shipment_id == sh.id).order_by(TransportLeg.sequence_no.asc()).all(),
        "routes": db.query(Route).filter(Route.organization_id == org_id, Route.shipment_id == sh.id).all(),
        "locations": db.query(LocationObservation).filter(LocationObservation.organization_id == org_id, LocationObservation.shipment_id == sh.id).order_by(LocationObservation.observed_at.desc()).limit(25).all(),
        "dock_sessions": db.query(DockSession).filter(DockSession.organization_id == org_id, DockSession.shipment_id == sh.id).all(),
        "cargo_inspections": db.query(CargoInspection).filter(CargoInspection.organization_id == org_id, CargoInspection.shipment_id == sh.id).all(),
        "cargo_incidents": db.query(CargoIncident).filter(CargoIncident.organization_id == org_id, CargoIncident.shipment_id == sh.id).all(),
        "telemetry": db.query(TelemetryRecord).filter(TelemetryRecord.organization_id == org_id, TelemetryRecord.shipment_id == sh.id).order_by(TelemetryRecord.recorded_at.desc()).limit(25).all(),
        "freight_invoices": db.query(FreightInvoice).filter(FreightInvoice.organization_id == org_id, FreightInvoice.shipment_id == sh.id).all(),
        "expenses": db.query(ExpenseTransaction).filter(ExpenseTransaction.organization_id == org_id, ExpenseTransaction.shipment_id == sh.id).all(),
        "financial_closure": db.query(ShipmentFinancialClosure).filter(ShipmentFinancialClosure.organization_id == org_id, ShipmentFinancialClosure.shipment_id == sh.id).first(),
        "latest_risk": db.query(RiskAssessment).filter(RiskAssessment.organization_id == org_id, RiskAssessment.shipment_id == sh.id).order_by(RiskAssessment.created_at.desc()).first(),
        "carbon_estimates": db.query(CarbonEmissionRecord).filter(CarbonEmissionRecord.organization_id == org_id, CarbonEmissionRecord.shipment_id == sh.id).all(),
        "returns": db.query(ReturnShipment).filter(ReturnShipment.organization_id == org_id, ReturnShipment.original_shipment_id == sh.id).all(),
    }


def _freshness_label(ts: datetime | None) -> tuple[str, int | None]:
    if ts is None:
        return "never_synced", None
    aware = ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts
    age_s = max(0, int((datetime.now(UTC) - aware).total_seconds()))
    if age_s <= 3600:
        return "fresh", age_s
    if age_s <= 86400:
        return "aging", age_s
    return "stale", age_s


@router.get("/integrations")
def list_integrations(
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    rows = (
        db.query(IntegrationConnector)
        .filter(IntegrationConnector.organization_id == ctx.organization.id)
        .order_by(IntegrationConnector.created_at.desc())
        .all()
    )
    logs = (
        db.query(IntegrationLog)
        .filter(IntegrationLog.organization_id == ctx.organization.id)
        .order_by(IntegrationLog.occurred_at.desc())
        .limit(40)
        .all()
    )
    latest_builtin_logs: dict[str, IntegrationLog] = {}
    for log in logs:
        if log.connector_id is None and log.event_type.startswith("builtin_test:"):
            pkey = log.event_type.split(":", 1)[1]
            if pkey not in latest_builtin_logs:
                latest_builtin_logs[pkey] = log

    or_log = latest_builtin_logs.get("openrouter")
    gm_log = latest_builtin_logs.get("google_maps")
    osrm_log = latest_builtin_logs.get("osrm")

    if not settings.OPENROUTER_API_KEY:
        or_state = "MISSING_CREDENTIALS"
    elif or_log and or_log.status == "failed":
        or_state = "DISCONNECTED"
    elif or_log and or_log.status == "processed":
        or_state = "LIVE"
    else:
        or_state = "MISSING_CREDENTIALS" if not settings.OPENROUTER_API_KEY else "SANDBOX"

    if not settings.GOOGLE_MAPS_API_KEY:
        gm_state = "MISSING_CREDENTIALS"
    elif gm_log and gm_log.status == "failed":
        gm_state = "DISCONNECTED"
    elif gm_log and gm_log.status == "processed":
        gm_state = "LIVE"
    else:
        gm_state = "SANDBOX"

    osrm_state = (
        "FALLBACK"
        if not settings.GOOGLE_MAPS_API_KEY and settings.OSRM_ENABLED
        else "LIVE"
        if osrm_log and osrm_log.status == "processed"
        else "FALLBACK"
    )

    builtin_status = [
        {
            "provider_key": "openrouter",
            "display_name": "OpenRouter AI Gateway",
            "category": "ai",
            "is_configured": bool(settings.OPENROUTER_API_KEY),
            "connection_status": or_state,
            "missing_requirements": [] if settings.OPENROUTER_API_KEY else ["OPENROUTER_API_KEY env var"],
            "last_tested_at": or_log.occurred_at if or_log else None,
            "last_error": or_log.error_message if or_log else None,
            "freshness": _freshness_label(or_log.occurred_at if or_log else None)[0],
        },
        {
            "provider_key": "google_maps",
            "display_name": "Google Maps Routes & Geocoding API",
            "category": "routing",
            "is_configured": bool(settings.GOOGLE_MAPS_API_KEY),
            "connection_status": gm_state,
            "missing_requirements": [] if settings.GOOGLE_MAPS_API_KEY else ["GOOGLE_MAPS_API_KEY env var (Routes + Geocoding)"],
            "last_tested_at": gm_log.occurred_at if gm_log else None,
            "last_error": gm_log.error_message if gm_log else None,
            "freshness": _freshness_label(gm_log.occurred_at if gm_log else None)[0],
        },
        {
            "provider_key": "osrm",
            "display_name": "OSRM & Local Haversine Routing",
            "category": "routing_fallback",
            "is_configured": bool(settings.OSRM_BASE_URL),
            "connection_status": osrm_state,
            "missing_requirements": [],
            "last_tested_at": osrm_log.occurred_at if osrm_log else None,
            "last_error": osrm_log.error_message if osrm_log else None,
            "freshness": _freshness_label(osrm_log.occurred_at if osrm_log else None)[0],
        },
    ]

    formatted_connectors = []
    for c in rows:
        freshness, age_s = _freshness_label(c.last_sync_at or c.last_tested_at)
        missing_reqs: list[str] = []
        if not c.is_configured:
            missing_reqs.append("Credentials / API token not saved")
        if not c.endpoint_url and not c.sandbox_mode:
            missing_reqs.append("Endpoint URL required for live sync")
        formatted_connectors.append(
            {
                "id": c.id,
                "provider_key": c.provider_key,
                "display_name": c.display_name,
                "category": c.category,
                "endpoint_url": c.endpoint_url,
                "auth_type": c.auth_type,
                "is_configured": c.is_configured,
                "sandbox_mode": c.sandbox_mode,
                "credential_hint": c.credential_hint,
                "connection_status": c.connection_status,
                "last_tested_at": c.last_tested_at,
                "last_sync_at": c.last_sync_at,
                "latency_ms": c.latency_ms,
                "freshness": freshness,
                "freshness_age_seconds": age_s,
                "missing_requirements": missing_reqs,
                "last_error": c.last_error,
            }
        )

    return {
        "builtin_providers": builtin_status,
        "connectors": formatted_connectors,
        "logs": logs,
    }


@router.post("/integrations/test-builtin/{provider_key}")
def test_builtin_provider(
    provider_key: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER)),
    db: Session = Depends(get_db),
):
    """Execute a genuine live connectivity probe for built-in gateways (OpenRouter, Google Maps, OSRM)."""
    settings = get_settings()
    key = provider_key.strip().lower()
    start = time.monotonic()

    if key == "openrouter":
        if not settings.OPENROUTER_API_KEY:
            log = IntegrationLog(
                organization_id=ctx.organization.id,
                event_type="builtin_test:openrouter",
                status="failed",
                error_message="OPENROUTER_API_KEY is missing.",
            )
            db.add(log)
            db.commit()
            return {"provider_key": key, "connection_status": "MISSING_CREDENTIALS", "error": log.error_message}
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/auth/key",
                    headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
                )
            latency_ms = int((time.monotonic() - start) * 1000)
            if resp.status_code == 200:
                log = IntegrationLog(
                    organization_id=ctx.organization.id,
                    event_type="builtin_test:openrouter",
                    status="processed",
                    payload_summary=f"OpenRouter /auth/key HTTP 200 ({latency_ms} ms)",
                )
                db.add(log)
                db.commit()
                return {"provider_key": key, "connection_status": "LIVE", "latency_ms": latency_ms}
            err = f"OpenRouter returned HTTP {resp.status_code}"
        except Exception as exc:
            latency_ms = int((time.monotonic() - start) * 1000)
            err = f"OpenRouter unreachable: {exc}"
        log = IntegrationLog(
            organization_id=ctx.organization.id,
            event_type="builtin_test:openrouter",
            status="failed",
            error_message=err[:300],
        )
        db.add(log)
        db.commit()
        return {"provider_key": key, "connection_status": "DISCONNECTED", "latency_ms": latency_ms, "error": err}

    if key == "google_maps":
        if not settings.GOOGLE_MAPS_API_KEY:
            log = IntegrationLog(
                organization_id=ctx.organization.id,
                event_type="builtin_test:google_maps",
                status="failed",
                error_message="GOOGLE_MAPS_API_KEY is missing; using OSRM/Haversine fallback.",
            )
            db.add(log)
            db.commit()
            return {"provider_key": key, "connection_status": "MISSING_CREDENTIALS", "error": log.error_message}
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": "Mumbai", "key": settings.GOOGLE_MAPS_API_KEY},
                )
            latency_ms = int((time.monotonic() - start) * 1000)
            data = resp.json() if resp.status_code == 200 else {}
            if resp.status_code == 200 and data.get("status") in {"OK", "ZERO_RESULTS"}:
                log = IntegrationLog(
                    organization_id=ctx.organization.id,
                    event_type="builtin_test:google_maps",
                    status="processed",
                    payload_summary=f"Google Maps Geocode API HTTP 200 ({latency_ms} ms)",
                )
                db.add(log)
                db.commit()
                return {"provider_key": key, "connection_status": "LIVE", "latency_ms": latency_ms}
            err = f"Google Maps API status={data.get('status', resp.status_code)}"
        except Exception as exc:
            latency_ms = int((time.monotonic() - start) * 1000)
            err = f"Google Maps API unreachable: {exc}"
        log = IntegrationLog(
            organization_id=ctx.organization.id,
            event_type="builtin_test:google_maps",
            status="failed",
            error_message=err[:300],
        )
        db.add(log)
        db.commit()
        return {"provider_key": key, "connection_status": "DISCONNECTED", "latency_ms": latency_ms, "error": err}

    if key == "osrm":
        from app.integrations.routing.service import compute_osrm_route

        res = compute_osrm_route([[19.076, 72.8777], [18.5204, 73.8567]])
        latency_ms = int((time.monotonic() - start) * 1000)
        if res is not None:
            log = IntegrationLog(
                organization_id=ctx.organization.id,
                event_type="builtin_test:osrm",
                status="processed",
                payload_summary=f"OSRM route test succeeded ({res['distance_km']} km, {latency_ms} ms)",
            )
            db.add(log)
            db.commit()
            return {"provider_key": key, "connection_status": "FALLBACK", "latency_ms": latency_ms}
        log = IntegrationLog(
            organization_id=ctx.organization.id,
            event_type="builtin_test:osrm",
            status="failed",
            error_message="OSRM unreachable/disabled; using local Haversine fallback.",
        )
        db.add(log)
        db.commit()
        return {"provider_key": key, "connection_status": "FALLBACK", "error": log.error_message}

    raise HTTPException(status_code=404, detail="Unknown built-in provider.")


@router.post("/integrations", status_code=201)
def upsert_integration_connector(
    payload: ConnectorUpsertPayload,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN)),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(IntegrationConnector)
        .filter(
            IntegrationConnector.organization_id == ctx.organization.id,
            IntegrationConnector.provider_key == payload.provider_key.strip().lower(),
        )
        .first()
    )
    secret_hash = (
        hashlib.sha256(payload.webhook_secret.encode("utf-8")).hexdigest()
        if payload.webhook_secret
        else None
    )
    raw_secret = payload.api_token or payload.webhook_secret
    cred_hint = f"••••{raw_secret[-4:]}" if raw_secret and len(raw_secret) >= 4 else None
    has_creds = bool(payload.is_configured or raw_secret)
    init_status = (
        "SANDBOX"
        if payload.sandbox_mode and not has_creds
        else "MISSING_CREDENTIALS"
        if not has_creds
        else "DISCONNECTED"
    )
    if conn is None:
        conn = IntegrationConnector(
            organization_id=ctx.organization.id,
            provider_key=payload.provider_key.strip().lower(),
            display_name=payload.display_name.strip(),
            category=payload.category,
            endpoint_url=payload.endpoint_url,
            auth_type=payload.auth_type,
            is_configured=has_creds,
            sandbox_mode=payload.sandbox_mode,
            credential_hint=cred_hint,
            connection_status=init_status,
            webhook_secret_hash=secret_hash,
        )
        db.add(conn)
    else:
        conn.display_name = payload.display_name.strip()
        conn.category = payload.category
        conn.endpoint_url = payload.endpoint_url
        conn.auth_type = payload.auth_type
        conn.sandbox_mode = payload.sandbox_mode
        conn.is_configured = has_creds
        if cred_hint:
            conn.credential_hint = cred_hint
        if secret_hash:
            conn.webhook_secret_hash = secret_hash
        conn.connection_status = init_status
    db.commit()
    db.refresh(conn)
    return {
        "id": conn.id,
        "provider_key": conn.provider_key,
        "connection_status": conn.connection_status,
        "is_configured": conn.is_configured,
        "credential_hint": conn.credential_hint,
    }


@router.post("/integrations/{connector_id}/test")
def test_integration_connector(
    connector_id: str,
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN)),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(IntegrationConnector)
        .filter(
            IntegrationConnector.id == connector_id,
            IntegrationConnector.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Integration connector not found.")

    now_utc = datetime.now(UTC)
    conn.last_tested_at = now_utc
    if not conn.is_configured:
        conn.connection_status = "SANDBOX" if conn.sandbox_mode else "MISSING_CREDENTIALS"
        conn.last_error = "Missing external credentials; operating in sandbox/adapter mode."
        status_label = "sandbox"
    elif not conn.endpoint_url:
        conn.connection_status = "MISSING_CREDENTIALS"
        conn.last_error = "Endpoint URL is required for live HTTP reachability testing."
        status_label = "failed"
    else:
        start = time.monotonic()
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(conn.endpoint_url)
            conn.latency_ms = int((time.monotonic() - start) * 1000)
            if 200 <= resp.status_code < 400:
                conn.connection_status = "LIVE"
                conn.last_sync_at = now_utc
                conn.last_error = None
                status_label = "processed"
            else:
                conn.connection_status = "DISCONNECTED"
                conn.last_error = f"Endpoint returned HTTP {resp.status_code}"
                status_label = "failed"
        except Exception as exc:
            conn.latency_ms = int((time.monotonic() - start) * 1000)
            conn.connection_status = "DISCONNECTED"
            conn.last_error = f"Endpoint unreachable: {exc}"[:300]
            status_label = "failed"

    db.add(
        IntegrationLog(
            organization_id=ctx.organization.id,
            connector_id=conn.id,
            event_type="connection_test",
            status=status_label,
            payload_summary=f"Tested {conn.provider_key} -> {conn.connection_status}",
            error_message=conn.last_error,
        )
    )
    db.commit()
    return {
        "id": conn.id,
        "connection_status": conn.connection_status,
        "last_tested_at": conn.last_tested_at,
        "last_sync_at": conn.last_sync_at,
        "latency_ms": conn.latency_ms,
        "last_error": conn.last_error,
    }


@router.post("/integrations/{connector_id}/webhook")
async def receive_signed_webhook(
    connector_id: str,
    request: Request,
    x_auditflow_signature: str | None = Header(default=None),
    x_idempotency_key: str | None = Header(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    conn = (
        db.query(IntegrationConnector)
        .filter(
            IntegrationConnector.id == connector_id,
            IntegrationConnector.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Connector not found.")
    raw_body = await request.body()
    if x_idempotency_key:
        dup = (
            db.query(IntegrationLog)
            .filter(
                IntegrationLog.organization_id == ctx.organization.id,
                IntegrationLog.connector_id == conn.id,
                IntegrationLog.idempotency_key == x_idempotency_key,
            )
            .first()
        )
        if dup:
            return {"deduplicated": True, "log_id": dup.id}

    sig_valid = True
    if conn.webhook_secret_hash:
        expected = hmac.new(
            conn.webhook_secret_hash.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        sig_valid = bool(x_auditflow_signature and hmac.compare_digest(expected, x_auditflow_signature))
        if not sig_valid:
            db.add(
                IntegrationLog(
                    organization_id=ctx.organization.id,
                    connector_id=conn.id,
                    event_type="webhook_rejected",
                    idempotency_key=x_idempotency_key,
                    signature_valid=False,
                    status="failed",
                    error_message="Invalid HMAC webhook signature.",
                )
            )
            db.commit()
            raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    log = IntegrationLog(
        organization_id=ctx.organization.id,
        connector_id=conn.id,
        event_type="webhook_ingested",
        idempotency_key=x_idempotency_key,
        signature_valid=sig_valid,
        status="processed",
        payload_summary=raw_body.decode("utf-8", errors="ignore")[:300],
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return {"processed": True, "log_id": log.id}

