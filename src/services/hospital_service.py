from sqlalchemy.orm import Session

from src.database import repository


def register_hospital(
    db: Session,
    hospital_name: str,
    total_beds: int,
    available_beds: int,
    latitude: float | None = None,
    longitude: float | None = None,
):
    if total_beds < 0 or available_beds < 0:
        raise ValueError("Bed counts cannot be negative.")

    if available_beds > total_beds:
        raise ValueError("Available beds cannot exceed total beds.")

    return repository.create_hospital(
        db=db,
        hospital_name=hospital_name,
        total_beds=total_beds,
        available_beds=available_beds,
        latitude=latitude,
        longitude=longitude,
    )


def get_hospital_details(db: Session, hospital_id: int):
    return repository.get_hospital(db, hospital_id)


def list_hospitals(db: Session):
    return repository.get_all_hospitals(db)


def update_hospital_capacity(
    db: Session,
    hospital_id: int,
    available_beds: int,
):
    hospital = repository.get_hospital(db, hospital_id)

    if hospital is None:
        return None

    if available_beds < 0:
        raise ValueError("Available beds cannot be negative.")

    if available_beds > hospital.total_beds:
        raise ValueError("Available beds cannot exceed total beds.")

    return repository.update_available_beds(
        db,
        hospital_id,
        available_beds,
    )


def update_hospital(db: Session, hospital_id: int, data: dict):
    hospital = repository.get_hospital(db, hospital_id)

    if hospital is None:
        return None

    total_beds = data.get("total_beds", hospital.total_beds)
    available_beds = data.get("available_beds", hospital.available_beds)

    if total_beds < 0 or available_beds < 0:
        raise ValueError("Bed counts cannot be negative.")

    if available_beds > total_beds:
        raise ValueError("Available beds cannot exceed total beds.")

    return repository.update_hospital(db, hospital_id, data)


def delete_hospital(db: Session, hospital_id: int):
    return repository.delete_hospital(db, hospital_id)


def get_hospital_summary(db: Session):
    hospitals = repository.get_all_hospitals(db)

    total_hospitals = len(hospitals)
    total_beds = sum(h.total_beds for h in hospitals)
    available_beds = sum(h.available_beds for h in hospitals)

    return {
        "total_hospitals": total_hospitals,
        "total_beds": total_beds,
        "available_beds": available_beds,
        "occupied_beds": total_beds - available_beds,
    }