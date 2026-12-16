from sqlalchemy.orm import Session

from src.database import repository


def _validate_resource(data: dict, current=None):
    quantity = data.get(
        "quantity",
        current.quantity if current else None,
    )

    available_quantity = data.get(
        "available_quantity",
        current.available_quantity if current else None,
    )

    if quantity is not None and quantity < 0:
        raise ValueError("Resource quantity cannot be negative.")

    if available_quantity is not None and available_quantity < 0:
        raise ValueError("Available quantity cannot be negative.")

    if (
        quantity is not None
        and available_quantity is not None
        and available_quantity > quantity
    ):
        raise ValueError(
            "Available quantity cannot exceed total quantity."
        )


def create_resource(db: Session, data: dict):
    data = data.copy()

    if "status" in data:
        data["status"] = data["status"].upper()

    _validate_resource(data)

    return repository.create_resource(db, data)


def get_resource_details(db: Session, resource_id: int):
    return repository.get_resource(db, resource_id)


def list_resources(db: Session):
    return repository.get_all_resources(db)


def update_resource(db: Session, resource_id: int, data: dict):
    resource = repository.get_resource(db, resource_id)

    if resource is None:
        return None

    data = data.copy()

    if "status" in data and data["status"] is not None:
        data["status"] = data["status"].upper()

    _validate_resource(data, current=resource)

    return repository.update_resource(db, resource_id, data)


def delete_resource(db: Session, resource_id: int):
    return repository.delete_resource(db, resource_id)