"""Endpoints for multimodal RAG search over indexed evidence."""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.auth.permissions import require_permission
from src.database.database import get_db
from src.services import evidence_index_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/evidence", tags=["Evidence"])


class EvidenceSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=evidence_index_service.MAX_TOP_K)
    modality: str | None = None
    incident_id: int | None = None


@router.post("/search", dependencies=[Depends(require_permission("evidence:read"))])
def search_evidence(request: EvidenceSearchRequest, db: Session = Depends(get_db)):
    """Search indexed images, video moments and documents together."""
    try:
        hits = evidence_index_service.search(
            db, request.query, request.top_k, request.modality, request.incident_id
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except Exception:
        logger.exception("Evidence search failed")
        raise HTTPException(status_code=502, detail="Search failed. Please try again later.")
    return {
        "query": request.query,
        "trust": evidence_index_service.TRUST_LABEL,
        "results": hits,
    }


@router.get("/index", dependencies=[Depends(require_permission("evidence:read"))])
def index_status(db: Session = Depends(get_db)):
    return evidence_index_service.index_status(db)
