
from functools import lru_cache

from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.database.database import get_db

from src.schemas.hospital import (
    HospitalCreateRequest,
    HospitalCapacityUpdateRequest
)

from src.services.hospital_service import (
    register_hospital,
    get_hospital_details,
    update_hospital_capacity,
    get_hospital_summary
)


# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="ReliefWeave AI",
    description="Emergency Response and Resource Coordination Platform",
    version="0.1.0"
)


# =====================================================
# REQUEST SCHEMAS
# =====================================================

class EmergencyRequest(BaseModel):

    goal: str = Field(
        min_length=10,
        max_length=2000
    )


# =====================================================
# RAG RESOURCE INITIALIZATION
# =====================================================

@lru_cache(maxsize=1)
def get_rag_resources():

    from src.workflows.agentic_rag import initialize_resources

    return initialize_resources()


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "ReliefWeave AI"
    }


# =====================================================
# HOSPITAL MANAGEMENT
# =====================================================

@app.post("/hospital", status_code=201)
def create_hospital_endpoint(
    request: HospitalCreateRequest,
    db: Session = Depends(get_db)
):

    try:

        hospital = register_hospital(
            db,
            request.hospital_name,
            request.total_beds,
            request.available_beds
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    return {
        "message": "Hospital created successfully",
        "hospital_id": hospital.hospital_id,
        "hospital_name": hospital.hospital_name,
        "total_beds": hospital.total_beds,
        "available_beds": hospital.available_beds
    }


@app.get("/hospital/{hospital_id}")
def get_hospital_endpoint(
    hospital_id: int,
    db: Session = Depends(get_db)
):

    hospital = get_hospital_details(
        db,
        hospital_id
    )

    if hospital is None:

        raise HTTPException(
            status_code=404,
            detail="Hospital not found"
        )

    return {
        "hospital_id": hospital.hospital_id,
        "hospital_name": hospital.hospital_name,
        "total_beds": hospital.total_beds,
        "available_beds": hospital.available_beds,
        "status": hospital.status
    }


@app.patch("/hospital/capacity")
def update_hospital_capacity_endpoint(
    request: HospitalCapacityUpdateRequest,
    db: Session = Depends(get_db)
):

    try:

        hospital = update_hospital_capacity(
            db,
            request.hospital_id,
            request.available_beds
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    if hospital is None:

        raise HTTPException(
            status_code=404,
            detail="Hospital not found"
        )

    return {
        "message": "Hospital capacity updated successfully",
        "hospital_id": hospital.hospital_id,
        "hospital_name": hospital.hospital_name,
        "total_beds": hospital.total_beds,
        "available_beds": hospital.available_beds
    }


# =====================================================
# HOSPITAL DASHBOARD SUMMARY
# =====================================================

@app.get("/hospitals/summary")
def hospital_summary_endpoint(
    db: Session = Depends(get_db)
):

    return get_hospital_summary(db)


# =====================================================
# EMERGENCY COORDINATION
# =====================================================

@app.post("/emergency/coordinate")
def coordinate_emergency(
    request: EmergencyRequest
):

    try:

        from src.workflows.supervisor_worker import run_supervisor_worker

        resources = get_rag_resources()

        result = run_supervisor_worker(
            goal=request.goal,
            resources=resources
        )

        return {
            "goal": result.get(
                "goal",
                request.goal
            ),
            "goal_status": result.get(
                "goal_status",
                "unknown"
            ),
            "final_response": result.get(
                "final_response",
                ""
            ),
            "analysis": result.get(
                "analysis",
                ""
            ),
            "validation_status": result.get(
                "validation_status",
                "unknown"
            ),
            "validation_reason": result.get(
                "validation_reason",
                ""
            ),
            "research_results": result.get(
                "research_results",
                []
            ),
            "blocked_results": result.get(
                "blocked_results",
                []
            )
        }

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=f"Emergency coordination failed: {str(error)}"
        )
