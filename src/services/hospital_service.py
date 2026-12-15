
from sqlalchemy.orm import Session

from src.database.repository import (
    get_hospital,
    get_all_hospitals,
    create_hospital,
    update_available_beds
)


def register_hospital(
    db: Session,
    hospital_name: str,
    total_beds: int,
    available_beds: int
):
    if available_beds > total_beds:
        raise ValueError(
            "Available beds cannot exceed total beds"
        )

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
    return get_hospital(
        db=db,
        hospital_id=hospital_id
    )


def update_hospital_capacity(
    db: Session,
    hospital_id: int,
    available_beds: int
):
    hospital = get_hospital(
        db=db,
        hospital_id=hospital_id
    )

    if hospital is None:
        return None

    if available_beds > hospital.total_beds:
        raise ValueError(
            "Available beds cannot exceed total beds"
        )

    updated_hospital = update_available_beds(
        db=db,
        hospital_id=hospital_id,
        available_beds=available_beds
    )

    return updated_hospital


def get_hospital_summary(db: Session):

    hospitals = get_all_hospitals(db)

    total_hospitals = len(hospitals)

    total_beds = sum(
        hospital.total_beds for hospital in hospitals
    )

    available_beds = sum(
        hospital.available_beds for hospital in hospitals
    )

    return {
        "total_hospitals": total_hospitals,
        "total_beds": total_beds,
        "available_beds": available_beds,
        "occupied_beds": total_beds - available_beds
    }
