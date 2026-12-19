"""Storage and validation for multimodal evidence (images, short videos, documents).

Uploaded files are untrusted. This module:
- accepts only an allow-list of file types and checks the real file content, not
  just the extension or the client-supplied content type;
- enforces per-type size limits while reading, so oversized uploads are never
  fully buffered;
- stores files under random names, so a client filename can never decide where
  a file is written.
"""

from __future__ import annotations

import io
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import filetype
from sqlalchemy.orm import Session

from src.database.models import Attachment, EvidenceChunk, Incident

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "data" / "uploads"

MB = 1024 * 1024

# extension -> (media_type, canonical mime type, size limit in bytes)
ALLOWED_TYPES = {
    ".jpg": ("image", "image/jpeg", 10 * MB),
    ".jpeg": ("image", "image/jpeg", 10 * MB),
    ".png": ("image", "image/png", 10 * MB),
    ".webp": ("image", "image/webp", 10 * MB),
    ".mp4": ("video", "video/mp4", 25 * MB),
    ".mov": ("video", "video/quicktime", 25 * MB),
    ".webm": ("video", "video/webm", 25 * MB),
    ".pdf": ("document", "application/pdf", 10 * MB),
    ".docx": (
        "document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        10 * MB,
    ),
    ".txt": ("document", "text/plain", 5 * MB),
}

CHUNK_SIZE = 1024 * 1024
MAX_NOTE_LENGTH = 500
MAX_NAME_LENGTH = 150


class UploadError(ValueError):
    """Raised when an upload is rejected. The message is safe to show to users."""


def allowed_extensions() -> list[str]:
    return sorted(ALLOWED_TYPES)


def clean_display_name(name: str | None) -> str:
    """Return a printable base name without any directory part."""
    base = (name or "").replace("\\", "/").split("/")[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return base[:MAX_NAME_LENGTH] or "upload"


def _read_limited(stream, limit: int) -> bytes:
    """Read an upload stream, refusing to buffer more than ``limit`` bytes."""
    buffer = io.BytesIO()
    total = 0
    while True:
        chunk = stream.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise UploadError(
                f"File is too large. The limit for this file type is {limit // MB} MB."
            )
        buffer.write(chunk)
    if total == 0:
        raise UploadError("The uploaded file is empty.")
    return buffer.getvalue()


def _verify_content(extension: str, media_type: str, data: bytes) -> None:
    """Confirm the bytes really are the type the extension claims."""
    if media_type == "image":
        from PIL import Image, UnidentifiedImageError

        try:
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
            raise UploadError("The file is not a valid image.") from None
        return

    if media_type == "video":
        kind = filetype.guess(data)
        if kind is None or not kind.mime.startswith("video/"):
            raise UploadError("The file is not a recognised video.")
        return

    if extension == ".pdf":
        from pypdf import PdfReader

        if not data.startswith(b"%PDF"):
            raise UploadError("The file is not a valid PDF.")
        try:
            PdfReader(io.BytesIO(data))
        except Exception:
            raise UploadError("The PDF could not be read.") from None
        return

    if extension == ".docx":
        from docx import Document

        try:
            Document(io.BytesIO(data))
        except Exception:
            raise UploadError("The file is not a valid Word document.") from None
        return

    if extension == ".txt":
        if b"\x00" in data:
            raise UploadError("The file is not a plain text document.")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise UploadError("Text files must be UTF-8 encoded.") from None


def save_upload(
    db: Session,
    *,
    stream,
    filename: str | None,
    uploaded_by: str,
    incident_id: int | None = None,
    note: str | None = None,
) -> Attachment:
    display_name = clean_display_name(filename)
    extension = Path(display_name).suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise UploadError(
            "Unsupported file type. Allowed types: "
            + ", ".join(allowed_extensions())
        )
    media_type, mime_type, limit = ALLOWED_TYPES[extension]

    if note is not None:
        note = note.strip() or None
        if note and len(note) > MAX_NOTE_LENGTH:
            raise UploadError(f"Note must be {MAX_NOTE_LENGTH} characters or fewer.")

    if incident_id is not None:
        exists = (
            db.query(Incident.incident_id)
            .filter(Incident.incident_id == incident_id)
            .first()
        )
        if exists is None:
            raise UploadError("The selected incident does not exist.")

    data = _read_limited(stream, limit)
    _verify_content(extension, media_type, data)

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{extension}"
    path = UPLOAD_DIR / stored_name
    path.write_bytes(data)

    record = Attachment(
        incident_id=incident_id,
        original_name=display_name,
        stored_name=stored_name,
        media_type=media_type,
        mime_type=mime_type,
        size_bytes=len(data),
        uploaded_by=uploaded_by,
        note=note,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return record


def list_attachments(db: Session, incident_id: int | None = None) -> list[Attachment]:
    query = db.query(Attachment)
    if incident_id is not None:
        query = query.filter(Attachment.incident_id == incident_id)
    return query.order_by(Attachment.attachment_id.desc()).all()


def get_attachment(db: Session, attachment_id: int) -> Attachment | None:
    return (
        db.query(Attachment)
        .filter(Attachment.attachment_id == attachment_id)
        .first()
    )


def file_path(record: Attachment) -> Path:
    """Resolve the stored path, refusing anything outside the upload folder."""
    path = (UPLOAD_DIR / record.stored_name).resolve()
    if UPLOAD_DIR.resolve() not in path.parents:
        raise FileNotFoundError("Invalid stored file path.")
    return path


def delete_attachment(db: Session, attachment_id: int) -> bool:
    record = get_attachment(db, attachment_id)
    if record is None:
        return False
    try:
        file_path(record).unlink(missing_ok=True)
    except FileNotFoundError:
        pass
    db.query(EvidenceChunk).filter(EvidenceChunk.attachment_id == attachment_id).delete()
    db.delete(record)
    db.commit()
    return True


def save_analysis(
    db: Session, record: Attachment, status: str, summary: str
) -> Attachment:
    record.analysis_status = status
    record.ai_summary = summary
    record.analyzed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(record)
    return record
