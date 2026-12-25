from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context
from app.core.database import get_db
from app.models.document import Document, DocumentVersion
from app.models.operations import Transporter
from app.models.shipment import Shipment
from app.models.verification import Finding

router = APIRouter(tags=["Search"])


@router.get("/search")
def global_search(
    q: str = Query(..., min_length=1, max_length=120),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    term = f"%{q.strip()}%"
    org_id = ctx.organization.id

    shipments = (
        db.query(Shipment)
        .filter(
            Shipment.organization_id == org_id,
            Shipment.is_archived.is_(False),
            or_(
                Shipment.reference_number.ilike(term),
                Shipment.exporter_name.ilike(term),
                Shipment.importer_name.ilike(term),
                Shipment.customer_name.ilike(term),
                Shipment.origin_country.ilike(term),
                Shipment.destination_country.ilike(term),
                Shipment.product_summary.ilike(term),
            ),
        )
        .order_by(Shipment.updated_at.desc())
        .limit(6)
        .all()
    )

    documents = (
        db.query(Document, DocumentVersion.original_filename, Shipment.reference_number)
        .join(DocumentVersion, DocumentVersion.document_id == Document.id)
        .join(Shipment, Shipment.id == Document.shipment_id)
        .filter(
            Document.organization_id == org_id,
            DocumentVersion.is_current.is_(True),
            or_(
                Document.document_type.ilike(term),
                DocumentVersion.original_filename.ilike(term),
                Shipment.reference_number.ilike(term),
            ),
        )
        .limit(6)
        .all()
    )

    transporters = (
        db.query(Transporter)
        .filter(
            Transporter.organization_id == org_id,
            or_(Transporter.name.ilike(term), Transporter.code.ilike(term)),
        )
        .limit(5)
        .all()
    )

    findings = (
        db.query(Finding, Shipment.reference_number)
        .join(Shipment, Shipment.id == Finding.shipment_id)
        .filter(
            Finding.organization_id == org_id,
            or_(
                Finding.title.ilike(term),
                Finding.rule_code.ilike(term),
                Finding.explanation.ilike(term),
            ),
        )
        .order_by(Finding.created_at.desc())
        .limit(6)
        .all()
    )

    return {
        "query": q.strip(),
        "shipments": [
            {
                "id": s.id,
                "reference_number": s.reference_number,
                "subtitle": f"{s.customer_name or s.importer_name} · {s.origin_country or '?'} → {s.destination_country or '?'}",
                "status": s.operational_status,
                "href": f"/shipments/{s.id}",
            }
            for s in shipments
        ],
        "documents": [
            {
                "id": d.id,
                "title": fname,
                "subtitle": f"{d.document_type.replace('_', ' ')} · {sref}",
                "status": d.processing_status,
                "href": f"/documents/{d.id}",
            }
            for d, fname, sref in documents
        ],
        "transporters": [
            {
                "id": t.id,
                "title": t.name,
                "subtitle": f"Code {t.code}",
                "href": "/custody",
            }
            for t in transporters
        ],
        "findings": [
            {
                "id": f.id,
                "title": f"{f.rule_code}: {f.title}",
                "subtitle": f"{sref} · {f.severity}",
                "status": f.status,
                "href": f"/findings?shipment_id={f.shipment_id}",
            }
            for f, sref in findings
        ],
    }

