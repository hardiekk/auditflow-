from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import CurrentContext, get_current_context, require_roles
from app.core.database import get_db
from app.models.auth import RoleName
from app.models.document import (
    Document,
    DocumentPage,
    DocumentType,
    DocumentVersion,
    ExtractedField,
    ExtractionJob,
    ProcessingStatus,
)
from app.models.shipment import Shipment, ShipmentStatus
from app.models.verification import CorrectionRequest
from app.normalization.normalizer import normalize_field_value
from app.schemas.document import (
    DocumentClassifyOverride,
    DocumentResponse,
    ExtractedFieldResponse,
    ExtractedFieldUpdate,
)
from app.services.audit import record_audit_event
from app.services.storage import LocalStorageService, validate_upload_bytes
from app.services.verification_service import run_shipment_verification
from app.workers.worker import enqueue_extraction_job

router = APIRouter(tags=["Documents"])


def _get_org_shipment(db: Session, org_id: str, shipment_id: str) -> Shipment:
    shipment = (
        db.query(Shipment)
        .filter(Shipment.id == shipment_id, Shipment.organization_id == org_id)
        .first()
    )
    if not shipment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found.")
    return shipment


@router.get("/documents")
def list_org_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    document_type: str | None = None,
    processing_status: str | None = None,
    shipment_id: str | None = None,
    search: str | None = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Document, Shipment.reference_number)
        .join(Shipment, Shipment.id == Document.shipment_id)
        .filter(Document.organization_id == ctx.organization.id)
    )
    if document_type:
        q = q.filter(Document.document_type == document_type)
    if processing_status:
        q = q.filter(Document.processing_status == processing_status)
    if shipment_id:
        q = q.filter(Document.shipment_id == shipment_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Document.document_type.ilike(like),
                Document.classification_evidence.ilike(like),
                Shipment.reference_number.ilike(like),
            )
        )

    total = q.count()
    rows = (
        q.order_by(Document.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for doc, ship_ref in rows:
        curr = (
            db.query(DocumentVersion)
            .filter(DocumentVersion.document_id == doc.id, DocumentVersion.is_current.is_(True))
            .first()
        )
        items.append(
            {
                "id": doc.id,
                "shipment_id": doc.shipment_id,
                "shipment_reference": ship_ref,
                "document_type": doc.document_type,
                "predicted_type": doc.predicted_type,
                "classification_confidence": doc.classification_confidence,
                "classification_uncertainty": doc.classification_uncertainty,
                "current_version_number": doc.current_version_number,
                "processing_status": doc.processing_status,
                "current_version": {
                    "id": curr.id,
                    "original_filename": curr.original_filename,
                    "mime_type": curr.mime_type,
                    "file_size_bytes": curr.file_size_bytes,
                    "page_count": curr.page_count,
                    "extraction_method": curr.extraction_method,
                    "sha256_hash": curr.sha256_hash,
                }
                if curr
                else None,
                "created_at": doc.created_at,
                "updated_at": doc.updated_at,
            }
        )
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/documents/{document_id}")
def get_document_detail(
    document_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == ctx.organization.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    shipment = db.get(Shipment, doc.shipment_id)
    curr = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id, DocumentVersion.is_current.is_(True))
        .first()
    )
    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_version_id == curr.id)
        .order_by(DocumentPage.page_number.asc())
        .all()
        if curr
        else []
    )
    fields = (
        db.query(ExtractedField)
        .filter(ExtractedField.document_version_id == curr.id)
        .order_by(ExtractedField.field_name.asc())
        .all()
        if curr
        else []
    )
    return {
        "id": doc.id,
        "shipment_id": doc.shipment_id,
        "shipment_reference": shipment.reference_number if shipment else None,
        "document_type": doc.document_type,
        "predicted_type": doc.predicted_type,
        "classification_method": doc.classification_method,
        "classification_confidence": doc.classification_confidence,
        "classification_uncertainty": doc.classification_uncertainty,
        "classification_evidence": doc.classification_evidence,
        "manual_override": doc.manual_override,
        "current_version_number": doc.current_version_number,
        "processing_status": doc.processing_status,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
        "versions": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "original_filename": v.original_filename,
                "mime_type": v.mime_type,
                "file_size_bytes": v.file_size_bytes,
                "sha256_hash": v.sha256_hash,
                "page_count": v.page_count,
                "extraction_status": v.extraction_status,
                "extraction_method": v.extraction_method,
                "extraction_error": v.extraction_error,
                "is_current": v.is_current,
                "correction_note": v.correction_note,
                "created_at": v.created_at,
            }
            for v in doc.versions
        ],
        "pages": [
            {
                "page_number": p.page_number,
                "width": p.width,
                "height": p.height,
                "raw_text": p.raw_text,
                "extraction_source": p.extraction_source,
                "ocr_quality_score": p.ocr_quality_score,
            }
            for p in pages
        ],
        "fields": [
            {
                "id": f.id,
                "field_name": f.field_name,
                "line_item_index": f.line_item_index,
                "raw_value": f.raw_value,
                "normalized_value": f.normalized_value,
                "unit": f.unit,
                "source_page": f.source_page,
                "bounding_box": f.bounding_box,
                "supporting_text": f.supporting_text,
                "extraction_method": f.extraction_method,
                "confidence": f.confidence,
                "confidence_type": f.confidence_type,
                "review_status": f.review_status,
                "evidence_verified": f.evidence_verified,
            }
            for f in fields
        ],
    }


@router.get("/shipments/{shipment_id}/documents", response_model=list[DocumentResponse])
def list_shipment_documents(
    shipment_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    _get_org_shipment(db, ctx.organization.id, shipment_id)
    docs = (
        db.query(Document)
        .filter(
            Document.shipment_id == shipment_id,
            Document.organization_id == ctx.organization.id,
        )
        .order_by(Document.created_at.asc())
        .all()
    )
    return docs


@router.post(
    "/shipments/{shipment_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    shipment_id: str,
    file: UploadFile = File(...),
    document_type: str = Form(DocumentType.UNKNOWN.value),
    sync_process: bool = Query(True),
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    shipment = _get_org_shipment(db, ctx.organization.id, shipment_id)
    content = await file.read()
    verified_mime, sha256_hex = validate_upload_bytes(content, file.content_type)

    # Duplicate detection within same shipment
    dup = (
        db.query(DocumentVersion)
        .join(Document, Document.id == DocumentVersion.document_id)
        .filter(
            Document.shipment_id == shipment.id,
            DocumentVersion.organization_id == ctx.organization.id,
            DocumentVersion.sha256_hash == sha256_hex,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate file detected (SHA-256 matches '{dup.original_filename}').",
        )

    ext = Path(file.filename or "document.pdf").suffix or ".pdf"
    storage = LocalStorageService()
    storage_key = storage.save_bytes(ctx.organization.id, shipment.id, ext, content)

    valid_types = {t.value for t in DocumentType}
    doc_type = document_type if document_type in valid_types else DocumentType.UNKNOWN.value
    manual_override = doc_type != DocumentType.UNKNOWN.value

    doc = Document(
        organization_id=ctx.organization.id,
        shipment_id=shipment.id,
        document_type=doc_type,
        manual_override=manual_override,
        current_version_number=1,
        processing_status=ProcessingStatus.QUEUED.value,
    )
    db.add(doc)
    db.flush()

    ver = DocumentVersion(
        organization_id=ctx.organization.id,
        document_id=doc.id,
        version_number=1,
        original_filename=(file.filename or "uploaded_document")[:300],
        mime_type=verified_mime,
        file_size_bytes=len(content),
        sha256_hash=sha256_hex,
        storage_key=storage_key,
        uploaded_by_id=ctx.user.id,
        extraction_status=ProcessingStatus.QUEUED.value,
        is_current=True,
    )
    db.add(ver)
    db.flush()

    db.add(
        ExtractionJob(
            organization_id=ctx.organization.id,
            document_version_id=ver.id,
            status="queued",
        )
    )
    if shipment.status == ShipmentStatus.DRAFT.value:
        shipment.status = ShipmentStatus.DOCUMENTS_UPLOADED.value

    record_audit_event(
        db,
        action="document.uploaded",
        entity_type="document",
        entity_id=doc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        document_version_id=ver.id,
        after_state={"filename": ver.original_filename, "sha256": sha256_hex, "type": doc_type},
    )
    db.commit()

    enqueue_extraction_job(ver.id, synchronous=sync_process)
    db.refresh(doc)
    return doc


@router.post("/documents/{document_id}/versions", response_model=DocumentResponse)
async def upload_corrected_version(
    document_id: str,
    file: UploadFile = File(...),
    correction_note: str = Form("Corrected document uploaded"),
    reverify: bool = Query(True),
    ctx: CurrentContext = Depends(require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR)),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == ctx.organization.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    content = await file.read()
    verified_mime, sha256_hex = validate_upload_bytes(content, file.content_type)

    # Preserve all prior versions: mark prior current=False without deleting
    prior_versions = db.query(DocumentVersion).filter(DocumentVersion.document_id == doc.id).all()
    for pv in prior_versions:
        pv.is_current = False

    new_ver_num = doc.current_version_number + 1
    doc.current_version_number = new_ver_num
    doc.processing_status = ProcessingStatus.QUEUED.value

    ext = Path(file.filename or "corrected.pdf").suffix or ".pdf"
    storage = LocalStorageService()
    storage_key = storage.save_bytes(ctx.organization.id, doc.shipment_id, ext, content)

    ver = DocumentVersion(
        organization_id=ctx.organization.id,
        document_id=doc.id,
        version_number=new_ver_num,
        original_filename=(file.filename or "corrected_document")[:300],
        mime_type=verified_mime,
        file_size_bytes=len(content),
        sha256_hash=sha256_hex,
        storage_key=storage_key,
        uploaded_by_id=ctx.user.id,
        extraction_status=ProcessingStatus.QUEUED.value,
        is_current=True,
        correction_note=correction_note,
    )
    db.add(ver)
    db.flush()

    db.add(
        ExtractionJob(
            organization_id=ctx.organization.id,
            document_version_id=ver.id,
            status="queued",
        )
    )

    # Update any open correction requests for this document
    open_reqs = (
        db.query(CorrectionRequest)
        .filter(
            CorrectionRequest.document_id == doc.id,
            CorrectionRequest.organization_id == ctx.organization.id,
            CorrectionRequest.status == "open",
        )
        .all()
    )
    for req in open_reqs:
        req.status = "submitted"
        req.submitted_version_id = ver.id

    record_audit_event(
        db,
        action="document.version_uploaded",
        entity_type="document_version",
        entity_id=ver.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        document_version_id=ver.id,
        after_state={"version_number": new_ver_num, "correction_note": correction_note},
    )
    db.commit()

    enqueue_extraction_job(ver.id, synchronous=True)

    if reverify:
        shipment = db.get(Shipment, doc.shipment_id)
        if shipment:
            run_shipment_verification(db, shipment=shipment, user_id=ctx.user.id)

    db.refresh(doc)
    return doc


@router.patch("/documents/{document_id}/classify", response_model=DocumentResponse)
def override_document_classification(
    document_id: str,
    payload: DocumentClassifyOverride,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == ctx.organization.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    valid_types = {t.value for t in DocumentType}
    if payload.document_type not in valid_types:
        raise HTTPException(status_code=400, detail="Unsupported document type.")
    before = {"document_type": doc.document_type}
    doc.document_type = payload.document_type
    doc.manual_override = True
    record_audit_event(
        db,
        action="document.classification_overridden",
        entity_type="document",
        entity_id=doc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        before_state=before,
        after_state={"document_type": doc.document_type},
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/document-versions/{version_id}/pages")
def get_document_pages(
    version_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.id == version_id,
            DocumentVersion.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="Document version not found.")
    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_version_id == ver.id)
        .order_by(DocumentPage.page_number.asc())
        .all()
    )
    return [
        {
            "page_number": p.page_number,
            "width": p.width,
            "height": p.height,
            "raw_text": p.raw_text,
            "extraction_source": p.extraction_source,
            "ocr_quality_score": p.ocr_quality_score,
        }
        for p in pages
    ]


@router.get("/document-versions/{version_id}/fields", response_model=list[ExtractedFieldResponse])
def get_extracted_fields(
    version_id: str,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.id == version_id,
            DocumentVersion.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="Document version not found.")
    return (
        db.query(ExtractedField)
        .filter(ExtractedField.document_version_id == ver.id)
        .order_by(ExtractedField.field_name.asc())
        .all()
    )


@router.patch("/extracted-fields/{field_id}", response_model=ExtractedFieldResponse)
def update_extracted_field(
    field_id: str,
    payload: ExtractedFieldUpdate,
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.COMPLIANCE_REVIEWER, RoleName.TRADE_OPERATOR)
    ),
    db: Session = Depends(get_db),
):
    field = (
        db.query(ExtractedField)
        .filter(
            ExtractedField.id == field_id,
            ExtractedField.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not field:
        raise HTTPException(status_code=404, detail="Extracted field not found.")

    before = {
        "raw_value": field.raw_value,
        "normalized_value": field.normalized_value,
        "review_status": field.review_status,
    }
    if payload.raw_value is not None:
        field.raw_value = payload.raw_value
        norm_val, norm_u = normalize_field_value(
            field.field_name, payload.raw_value, payload.unit or field.unit
        )
        field.normalized_value = payload.normalized_value or norm_val
        field.unit = norm_u
    elif payload.normalized_value is not None:
        field.normalized_value = payload.normalized_value
    if payload.unit is not None:
        field.unit = payload.unit

    field.review_status = payload.review_status
    field.corrected_by_id = ctx.user.id

    record_audit_event(
        db,
        action="extracted_field.updated",
        entity_type="extracted_field",
        entity_id=field.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        document_version_id=field.document_version_id,
        before_state=before,
        after_state={
            "raw_value": field.raw_value,
            "normalized_value": field.normalized_value,
            "review_status": field.review_status,
        },
    )
    db.commit()
    db.refresh(field)
    return field


@router.get("/document-versions/{version_id}/download")
def download_document_version(
    version_id: str,
    inline: bool = Query(False),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ver = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.id == version_id,
            DocumentVersion.organization_id == ctx.organization.id,
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="Document version not found.")

    storage = LocalStorageService()
    path = storage.get_path(ver.storage_key)
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=str(path),
        media_type=ver.mime_type,
        filename=ver.original_filename,
        headers={"Content-Disposition": f'{disposition}; filename="{ver.original_filename}"'},
    )


@router.post("/documents/{document_id}/retry")
def retry_document_extraction(
    document_id: str,
    synchronous: bool = Query(True),
    ctx: CurrentContext = Depends(
        require_roles(RoleName.ORG_ADMIN, RoleName.TRADE_OPERATOR, RoleName.COMPLIANCE_REVIEWER)
    ),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == ctx.organization.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    ver = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id, DocumentVersion.is_current.is_(True))
        .first()
    )
    if not ver:
        raise HTTPException(status_code=404, detail="No current document version found.")

    ver.extraction_status = ProcessingStatus.PENDING.value
    ver.extraction_error = None
    doc.processing_status = ProcessingStatus.PENDING.value
    record_audit_event(
        db,
        action="document.extraction_retried",
        entity_type="document",
        entity_id=doc.id,
        organization_id=ctx.organization.id,
        user_id=ctx.user.id,
        document_version_id=ver.id,
    )
    db.commit()
    enqueue_extraction_job(ver.id, synchronous=synchronous)
    db.refresh(doc)
    db.refresh(ver)
    return {
        "document_id": doc.id,
        "version_id": ver.id,
        "processing_status": doc.processing_status,
        "extraction_status": ver.extraction_status,
        "extraction_error": ver.extraction_error,
    }
