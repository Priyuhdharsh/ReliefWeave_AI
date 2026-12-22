"""Audit log, AI recommendation review and system status endpoints."""

import os
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.auth.models import User
from src.auth.permissions import ROLE_PERMISSIONS, get_current_user, require_permission
from src.core.config import load_config
from src.database.database import get_db
from src.database.models import Attachment, EvidenceChunk, Hospital, Incident, Resource, Shelter
from src.services import audit_service

router = APIRouter(tags=["System"])

# The tools the MCP server (src/mcp/server.py) registers.
MCP_CATALOG = [
    {"name": "search_emergency_knowledge", "kind": "tool",
     "description": "Hybrid search (FAISS + BM25) with reranking over the emergency knowledge base."},
    {"name": "emergency_response", "kind": "prompt",
     "description": "Prompt for producing an emergency response plan from retrieved evidence."},
    {"name": "analyze_emergency_evidence", "kind": "prompt",
     "description": "Prompt for assessing how well evidence supports an answer."},
]


class RecommendationReview(BaseModel):
    goal: str = Field(min_length=3, max_length=500)
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=500)


@router.post("/emergency/review", dependencies=[Depends(require_permission("ai:use"))])
def review_recommendation(
    request: RecommendationReview,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Human approval: the coordinator approves or rejects an AI recommendation.

    This records the decision. The system recommends; it never dispatches.
    """
    detail = f"Goal: {request.goal}" + (f" | Note: {request.note}" if request.note else "")
    audit_service.record(
        db, f"recommendation.{request.decision}", user.username, user.role,
        "POST", "/emergency/review", 200, detail,
    )
    return {"message": f"Recommendation {request.decision}.", "decision": request.decision}


@router.get("/audit", dependencies=[Depends(require_permission("audit:read"))])
def list_audit(
    limit: int = Query(default=100, ge=1, le=audit_service.MAX_LIMIT),
    username: str | None = None,
    action: str | None = None,
    db: Session = Depends(get_db),
):
    return [audit_service.entry_response(i) for i in audit_service.list_entries(db, limit, username, action)]


@router.get("/system/status", dependencies=[Depends(require_permission("settings:manage"))])
def system_status(db: Session = Depends(get_db)):
    config = load_config()
    embedding = getattr(config.embedding, config.embedding.provider)
    return {
        "llm": {"provider": config.llm.provider, "model": config.llm.openai.model,
                "api_key_configured": bool(os.getenv("OPENAI_API_KEY"))},
        "embedding": {"provider": config.embedding.provider, "model": embedding.model},
        "retrieval": {
            "semantic_weight": config.hybrid.weights.semantic, "bm25_weight": config.hybrid.weights.bm25,
            "k_semantic": config.hybrid.k_semantic, "k_sparse": config.hybrid.k_sparse,
            "crag_max_retries": config.crag.max_retries,
        },
        "mcp": {"server_name": config.mcp.server_name, "transport": config.mcp.transport, "catalog": MCP_CATALOG},
        "data": {
            "incidents": db.query(Incident).count(), "hospitals": db.query(Hospital).count(),
            "shelters": db.query(Shelter).count(), "resources": db.query(Resource).count(),
            "attachments": db.query(Attachment).count(), "indexed_evidence_chunks": db.query(EvidenceChunk).count(),
        },
    }


@router.get("/me/permissions")
def my_permissions(user: User = Depends(get_current_user)):
    return {"role": user.role, "permissions": sorted(ROLE_PERMISSIONS.get(user.role, set()))}
