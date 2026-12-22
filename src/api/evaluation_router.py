"""Endpoints for the RAGAS evaluation."""

import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.auth.permissions import require_permission
from src.evaluation.ragas_evaluation import load_report
from src.services import ragas_service

router = APIRouter(prefix="/evaluations/ragas", tags=["Evaluation"])


class RagasRunRequest(BaseModel):
    limit: int | None = Field(default=None, ge=1, le=50)


@router.get("", dependencies=[Depends(require_permission("evaluations:read"))])
def get_ragas_status():
    """Current run state and the latest saved report (null if none yet)."""
    return {"run": ragas_service.get_state(), "report": load_report()}


@router.post("/run", status_code=202, dependencies=[Depends(require_permission("evaluations:run"))])
def run_ragas(request: RagasRunRequest | None = None):
    """Start an evaluation in the background. It makes many OpenAI calls."""
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured.")

    limit = request.limit if request else None
    if not ragas_service.start_run(limit):
        raise HTTPException(status_code=409, detail="An evaluation is already running.")
    return {"run": ragas_service.get_state()}
