from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session

from src.database.database import get_db
from src.schemas.hospital import (
    HospitalCreateRequest,
    HospitalCapacityUpdateRequest
)
from src.services.hospital_service import (
    register_hospital,
    get_hospital_details,
    update_hospital_capacity
)

app = FastAPI(
    title="ReliefWeave AI",
    description="Emergency Response and Resource Coordination Platform",
    version="0.1.0"
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "ReliefWeave AI"
    }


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
        raise HTTPException(status_code=400, detail=str(error))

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
    hospital = get_hospital_details(db, hospital_id)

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
        raise HTTPException(status_code=400, detail=str(error))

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