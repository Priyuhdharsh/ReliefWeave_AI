
from sqlalchemy.orm import Session

from src.database.models import Hospital


def get_hospital(
    db: Session,
    hospital_id: int
):
    return (
        db.query(Hospital)
        .filter(Hospital.hospital_id == hospital_id)
        .first()
    )


def get_all_hospitals(db: Session):
    return db.query(Hospital).all()


def update_available_beds(
    db: Session,
    hospital_id: int,
    available_beds: int
):
    hospital = get_hospital(db, hospital_id)

    if hospital is None:
        return None

    try:
        hospital.available_beds = available_beds

        db.commit()
        db.refresh(hospital)

        return hospital

    except Exception:
        db.rollback()
        raise


def create_hospital(
    db: Session,
    hospital_name: str,
    total_beds: int,
    available_beds: int
):
    hospital = Hospital(
        hospital_name=hospital_name,
        total_beds=total_beds,
        available_beds=available_beds
    )

    try:
        db.add(hospital)
        db.commit()
        db.refresh(hospital)

        return hospital

    except Exception:
        db.rollback()
        raise
