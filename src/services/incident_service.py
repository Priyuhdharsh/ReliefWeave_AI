from sqlalchemy.orm import Session

from src.database import repository


VALID_SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}

VALID_STATUSES = {
    "REPORTED",
    "VERIFIED",
    "IN_PROGRESS",
    "RESOLVED",
}


def _validate_incident(data: dict):
    severity = data.get("severity")
    status = data.get("status")
    affected_people = data.get("affected_people")

    if severity is not None and severity.upper() not in VALID_SEVERITIES:
        raise ValueError(
            f"Invalid severity. Allowed values: {sorted(VALID_SEVERITIES)}"
        )

    if status is not None and status.upper() not in VALID_STATUSES:
        raise ValueError(
            f"Invalid incident status. Allowed values: {sorted(VALID_STATUSES)}"
        )

    if affected_people is not None and affected_people < 0:
        raise ValueError("Affected people cannot be negative.")


def create_incident(db: Session, data: dict):
    data = data.copy()

    if "severity" in data:
        data["severity"] = data["severity"].upper()

    if "status" in data:
        data["status"] = data["status"].upper()

    _validate_incident(data)

    return repository.create_incident(db, data)


def get_incident_details(db: Session, incident_id: int):
    return repository.get_incident(db, incident_id)


def list_incidents(db: Session):
    return repository.get_all_incidents(db)


def update_incident(db: Session, incident_id: int, data: dict):
    incident = repository.get_incident(db, incident_id)

    if incident is None:
        return None

    data = data.copy()

    if "severity" in data and data["severity"] is not None:
        data["severity"] = data["severity"].upper()

    if "status" in data and data["status"] is not None:
        data["status"] = data["status"].upper()

    _validate_incident(data)

    return repository.update_incident(db, incident_id, data)


def delete_incident(db: Session, incident_id: int):
    return repository.delete_incident(db, incident_id)