"""Endpoints for multimodal evidence: images, short videos and documents."""

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from src.auth.models import User
from src.auth.permissions import require_permission
from src.database.database import get_db
from src.database.models import Incident
from src.services import attachment_service, evidence_index_service
from src.services.attachment_service import UploadError
from src.services.media_analysis import AnalysisUnavailable, analyze_safely

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/attachments", tags=["Evidence"])


def attachment_response(item) -> dict:
    return {
        "attachment_id": item.attachment_id,
        "incident_id": item.incident_id,
        "original_name": item.original_name,
        "media_type": item.media_type,
        "mime_type": item.mime_type,
        "size_bytes": item.size_bytes,
        "uploaded_by": item.uploaded_by,
        "note": item.note,
        "analysis_status": item.analysis_status,
        "ai_summary": item.ai_summary,
        "analyzed_at": item.analyzed_at,
        "created_at": item.created_at,
    }


def _get_or_404(db: Session, attachment_id: int):
    record = attachment_service.get_attachment(db, attachment_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Attachment not found")
    return record


@router.get("/types")
def supported_types(_: User = Depends(require_permission("evidence:read"))):
    return {
        "extensions": attachment_service.allowed_extensions(),
        "limits_mb": {
            ext: limit // attachment_service.MB
            for ext, (_, _, limit) in attachment_service.ALLOWED_TYPES.items()
        },
    }


@router.post("", status_code=201)
def upload_attachment(
    file: UploadFile = File(...),
    incident_id: int | None = Form(default=None),
    note: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("evidence:write")),
):
    try:
        record = attachment_service.save_upload(
            db,
            stream=file.file,
            filename=file.filename,
            uploaded_by=user.username,
            incident_id=incident_id,
            note=note,
        )
    except UploadError as error:
        raise HTTPException(status_code=400, detail=str(error))
    finally:
        file.file.close()

    return {"message": "File uploaded successfully", **attachment_response(record)}


@router.get("", dependencies=[Depends(require_permission("evidence:read"))])
def list_attachments(incident_id: int | None = None, db: Session = Depends(get_db)):
    return [
        attachment_response(item)
        for item in attachment_service.list_attachments(db, incident_id)
    ]


@router.get("/{attachment_id}", dependencies=[Depends(require_permission("evidence:read"))])
def get_attachment(attachment_id: int, db: Session = Depends(get_db)):
    return attachment_response(_get_or_404(db, attachment_id))


@router.get("/{attachment_id}/file", dependencies=[Depends(require_permission("evidence:read"))])
def download_attachment(attachment_id: int, db: Session = Depends(get_db)):
    record = _get_or_404(db, attachment_id)
    try:
        path = attachment_service.file_path(record)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Stored file not found")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found")

    return FileResponse(
        path,
        media_type=record.mime_type,
        filename=record.original_name,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.post("/{attachment_id}/analyze")
def analyze(
    attachment_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("evidence:analyze")),
):
    record = _get_or_404(db, attachment_id)

    incident_title = None
    if record.incident_id is not None:
        incident = (
            db.query(Incident)
            .filter(Incident.incident_id == record.incident_id)
            .first()
        )
        incident_title = incident.title if incident else None

    try:
        stored = attachment_service.file_path(record)
    except FileNotFoundError:
        stored = None
    if stored is None or not stored.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found")

    status, summary = analyze_safely(record, incident_title)

    record = attachment_service.save_analysis(db, record, status, summary)
    return attachment_response(record)


@router.post("/{attachment_id}/index")
def index_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("evidence:index")),
):
    """Make this file searchable by the multimodal RAG (makes AI and embedding calls)."""
    record = _get_or_404(db, attachment_id)
    try:
        stored = attachment_service.file_path(record)
    except FileNotFoundError:
        stored = None
    if stored is None or not stored.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found")

    try:
        result = evidence_index_service.index_attachment(db, record, user.username)
    except AnalysisUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except Exception:
        logger.exception("Evidence indexing failed")
        raise HTTPException(status_code=502, detail="Indexing failed. Please try again later.")
    return {"attachment_id": attachment_id, **result}


@router.delete("/{attachment_id}/index", dependencies=[Depends(require_permission("evidence:index"))])
def remove_attachment_index(attachment_id: int, db: Session = Depends(get_db)):
    _get_or_404(db, attachment_id)
    return {"removed_chunks": evidence_index_service.remove_index(db, attachment_id)}


@router.delete("/{attachment_id}", dependencies=[Depends(require_permission("evidence:delete"))])
def delete_attachment(attachment_id: int, db: Session = Depends(get_db)):
    if not attachment_service.delete_attachment(db, attachment_id):
        raise HTTPException(status_code=404, detail="Attachment not found")
    return {"message": "Attachment deleted successfully"}
