from sqlalchemy.orm import Session

from src.database.repository import (
    get_hospital,
    create_hospital,
    update_available_beds
)


def register_hospital(
    db: Session,
    hospital_name: str,
    total_beds: int,
    available_beds: int
):
    # Check available beds against total beds
    if available_beds > total_beds:
        raise ValueError(
            "Available beds cannot exceed total beds"
        )

    # Create hospital record
    hospital = create_hospital(
        db=db,
        hospital_name=hospital_name,
        total_beds=total_beds,
        available_beds=available_beds
    )

    return hospital


def get_hospital_details(
    db: Session,
    hospital_id: int
):
    hospital = get_hospital(
        db=db,
        hospital_id=hospital_id
    )

    return hospital


def update_hospital_capacity(
    db: Session,
    hospital_id: int,
    available_beds: int
):
    # Find hospital
    hospital = get_hospital(
        db=db,
        hospital_id=hospital_id
    )

    if hospital is None:
        return None

    # Business validation
    if available_beds > hospital.total_beds:
        raise ValueError(
            "Available beds cannot exceed total beds"
        )

    # Update through repository
    updated_hospital = update_available_beds(
        db=db,
        hospital_id=hospital_id,
        available_beds=available_beds
    )

    return updated_hospital