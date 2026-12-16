from sqlalchemy.orm import Session

from src.database import repository


def _validate_shelter(data: dict, current=None):
    capacity = data.get(
        "capacity",
        current.capacity if current else None,
    )

    occupied_count = data.get(
        "occupied_count",
        current.occupied_count if current else None,
    )

    if capacity is not None and capacity < 0:
        raise ValueError("Shelter capacity cannot be negative.")

    if occupied_count is not None and occupied_count < 0:
        raise ValueError("Occupied count cannot be negative.")

    if (
        capacity is not None
        and occupied_count is not None
        and occupied_count > capacity
    ):
        raise ValueError(
            "Occupied count cannot exceed shelter capacity."
        )


def create_shelter(db: Session, data: dict):
    data = data.copy()

    if "status" in data:
        data["status"] = data["status"].upper()

    _validate_shelter(data)

    return repository.create_shelter(db, data)


def get_shelter_details(db: Session, shelter_id: int):
    return repository.get_shelter(db, shelter_id)


def list_shelters(db: Session):
    return repository.get_all_shelters(db)


def update_shelter(db: Session, shelter_id: int, data: dict):
    shelter = repository.get_shelter(db, shelter_id)

    if shelter is None:
        return None

    data = data.copy()

    if "status" in data and data["status"] is not None:
        data["status"] = data["status"].upper()

    _validate_shelter(data, current=shelter)

    return repository.update_shelter(db, shelter_id, data)


def delete_shelter(db: Session, shelter_id: int):
    return repository.delete_shelter(db, shelter_id)