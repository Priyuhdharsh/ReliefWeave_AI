
from sqlalchemy.orm import Session

from src.database.models import (
    Hospital,
    Incident,
    Resource,
    Shelter
)


# =====================================================
# SHARED DATABASE OPERATIONS
# =====================================================

def _create_record(db: Session, model, data: dict):

    record = model(**data)

    try:
        db.add(record)
        db.commit()
        db.refresh(record)

        return record

    except Exception:
        db.rollback()
        raise


def _get_record(db: Session, model, record_id: int, id_field: str):

    return (
        db.query(model)
        .filter(getattr(model, id_field) == record_id)
        .first()
    )


def _get_all_records(db: Session, model):

    return (
        db.query(model)
        .order_by(model.__table__.primary_key.columns.values()[0])
        .all()
    )


def _update_record(
    db: Session,
    model,
    record_id: int,
    id_field: str,
    update_data: dict
):

    record = _get_record(
        db,
        model,
        record_id,
        id_field
    )

    if record is None:
        return None

    try:

        for field, value in update_data.items():

            if hasattr(model, field) and field != id_field:
                setattr(record, field, value)

        db.commit()
        db.refresh(record)

        return record

    except Exception:
        db.rollback()
        raise


def _delete_record(
    db: Session,
    model,
    record_id: int,
    id_field: str
):

    record = _get_record(
        db,
        model,
        record_id,
        id_field
    )

    if record is None:
        return False

    try:

        db.delete(record)
        db.commit()

        return True

    except Exception:
        db.rollback()
        raise


# =====================================================
# HOSPITAL REPOSITORY
# =====================================================

def get_hospital(db: Session, hospital_id: int):

    return _get_record(
        db, Hospital, hospital_id, "hospital_id"
    )


def get_all_hospitals(db: Session):

    return _get_all_records(db, Hospital)


def create_hospital(
    db: Session,
    hospital_name: str,
    total_beds: int,
    available_beds: int,
    latitude: float | None = None,
    longitude: float | None = None,
):

    return _create_record(
        db,
        Hospital,
        {
            "hospital_name": hospital_name,
            "total_beds": total_beds,
            "available_beds": available_beds,
            "latitude": latitude,
            "longitude": longitude,
        }
    )


def update_hospital(
    db: Session,
    hospital_id: int,
    update_data: dict
):

    return _update_record(
        db, Hospital, hospital_id, "hospital_id", update_data
    )


def update_available_beds(
    db: Session,
    hospital_id: int,
    available_beds: int
):

    return update_hospital(
        db,
        hospital_id,
        {"available_beds": available_beds}
    )


def delete_hospital(db: Session, hospital_id: int):

    return _delete_record(
        db, Hospital, hospital_id, "hospital_id"
    )


# =====================================================
# INCIDENT REPOSITORY
# =====================================================

def get_incident(db: Session, incident_id: int):

    return _get_record(
        db, Incident, incident_id, "incident_id"
    )


def get_all_incidents(db: Session):

    return _get_all_records(db, Incident)


def create_incident(db: Session, data: dict):

    return _create_record(db, Incident, data)


def update_incident(
    db: Session,
    incident_id: int,
    update_data: dict
):

    return _update_record(
        db, Incident, incident_id, "incident_id", update_data
    )


def delete_incident(db: Session, incident_id: int):

    return _delete_record(
        db, Incident, incident_id, "incident_id"
    )


# =====================================================
# RESOURCE REPOSITORY
# =====================================================

def get_resource(db: Session, resource_id: int):

    return _get_record(
        db, Resource, resource_id, "resource_id"
    )


def get_all_resources(db: Session):

    return _get_all_records(db, Resource)


def create_resource(db: Session, data: dict):

    return _create_record(db, Resource, data)


def update_resource(
    db: Session,
    resource_id: int,
    update_data: dict
):

    return _update_record(
        db, Resource, resource_id, "resource_id", update_data
    )


def delete_resource(db: Session, resource_id: int):

    return _delete_record(
        db, Resource, resource_id, "resource_id"
    )


# =====================================================
# SHELTER REPOSITORY
# =====================================================

def get_shelter(db: Session, shelter_id: int):

    return _get_record(
        db, Shelter, shelter_id, "shelter_id"
    )


def get_all_shelters(db: Session):

    return _get_all_records(db, Shelter)


def create_shelter(db: Session, data: dict):

    return _create_record(db, Shelter, data)


def update_shelter(
    db: Session,
    shelter_id: int,
    update_data: dict
):

    return _update_record(
        db, Shelter, shelter_id, "shelter_id", update_data
    )


def delete_shelter(db: Session, shelter_id: int):

    return _delete_record(
        db, Shelter, shelter_id, "shelter_id"
    )
