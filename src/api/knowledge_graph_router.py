"""Endpoints for the knowledge graph and Graph RAG."""

import os

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.auth.permissions import require_permission
from src.database.database import get_db
from src.services import knowledge_graph_service as service

router = APIRouter(prefix="/knowledge-graph", tags=["Knowledge Graph"])

NODE_TYPES = {"incident", "hospital", "shelter", "resource", "location", "category", "evidence", "document"}


class GraphQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    hops: int = Field(default=2, ge=0, le=4)
    max_facts: int = Field(default=25, ge=1, le=60)
    generate_answer: bool = False


@router.get("", dependencies=[Depends(require_permission("graph:read"))])
def graph_summary(db: Session = Depends(get_db)):
    return service.summarize(service.get_graph(db))


@router.get("/export", dependencies=[Depends(require_permission("graph:read"))])
def graph_export(
    types: str | None = Query(default=None, description="Comma-separated node types"),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    selected = {t.strip() for t in types.split(",") if t.strip()} if types else None
    if selected and not selected <= NODE_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown node types. Allowed: {sorted(NODE_TYPES)}")
    return service.export(service.get_graph(db), selected, limit)


@router.get("/node/{node_id:path}", dependencies=[Depends(require_permission("graph:read"))])
def graph_node(node_id: str, db: Session = Depends(get_db)):
    result = service.neighbors(service.get_graph(db), node_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Node not found")
    return result


@router.post("/query", dependencies=[Depends(require_permission("graph:read"))])
def graph_query(request: GraphQueryRequest, db: Session = Depends(get_db)):
    llm = None
    if request.generate_answer:
        if not os.getenv("OPENAI_API_KEY"):
            raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured.")
        from src.models.llm import get_llm
        llm = get_llm()
    return service.query(db, request.question, request.hops, request.max_facts, llm=llm)


@router.post("/rebuild", dependencies=[Depends(require_permission("graph:build"))])
def graph_rebuild(db: Session = Depends(get_db)):
    return service.summarize(service.get_graph(db, refresh=True))
