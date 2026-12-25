from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class TransporterCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=2, max_length=60)
    mode_capabilities: list[str] = Field(default_factory=list)
    contact_email: str | None = None
    contact_phone: str | None = None


class TransporterResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    code: str
    mode_capabilities: list[str]
    contact_email: str | None
    contact_phone: str | None
    rating_score: float | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ShipmentEventCreate(BaseModel):
    event_type: str = Field(min_length=2, max_length=60)
    operational_status: str | None = None
    title: str = Field(min_length=2, max_length=240)
    description: str | None = None
    location_name: str | None = None
    occurred_at: datetime | None = None
    source_type: str = Field(default="manual", max_length=40)
    idempotency_key: str | None = Field(default=None, max_length=120)
    metadata_json: dict | None = None


class ShipmentEventResponse(BaseModel):
    id: str
    shipment_id: str
    event_type: str
    operational_status: str | None
    title: str
    description: str | None
    location_name: str | None
    occurred_at: datetime
    source_type: str
    idempotency_key: str | None
    actor_user_id: str | None
    metadata_json: dict | None
    evidence_hash: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class HandoverEvidenceCreate(BaseModel):
    document_id: str | None = None
    document_version_id: str | None = None
    evidence_type: str = Field(default="pod", max_length=40)
    notes: str | None = None


class HandoverEvidenceResponse(BaseModel):
    id: str
    handover_id: str
    document_id: str | None
    document_version_id: str | None
    evidence_type: str
    sha256_hash: str | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CustodyHandoverCreate(BaseModel):
    sender_name: str = Field(min_length=1, max_length=200)
    sender_role: str = Field(default="shipper", max_length=80)
    receiver_name: str = Field(min_length=1, max_length=200)
    receiver_role: str = Field(default="carrier", max_length=80)
    location_name: str = Field(min_length=1, max_length=200)
    handed_over_at: datetime | None = None
    condition_status: str = Field(default="good", pattern="^(good|damaged|shortage|sealed|unverified)$")
    quantity_expected: Decimal | None = Field(default=None, ge=0)
    quantity_received: Decimal | None = Field(default=None, ge=0)
    unit: str | None = None
    acknowledgment_type: str = Field(
        default="pending", pattern="^(signature|otp|digital_ack|pending)$"
    )
    acknowledged_by: str | None = None
    discrepancy_notes: str | None = None


class CustodyHandoverResponse(BaseModel):
    id: str
    shipment_id: str
    sequence_no: int
    sender_name: str
    sender_role: str
    receiver_name: str
    receiver_role: str
    location_name: str
    handed_over_at: datetime
    condition_status: str
    quantity_expected: Decimal | None
    quantity_received: Decimal | None
    unit: str | None
    acknowledgment_type: str
    acknowledged_by: str | None
    discrepancy_flag: bool
    discrepancy_notes: str | None
    verification_status: str
    evidence_items: list[HandoverEvidenceResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}

