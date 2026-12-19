
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database.database import Base
from src.database import models
from src.database.repository import (
    create_hospital,
    create_incident,
    create_resource,
    create_shelter,
)
from src.services.agent_map_service import collect_agent_map_entities


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)
    session = TestingSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_collects_all_four_entity_types(db):
    create_hospital(
        db, "Test Hospital", 100, 80, 13.08, 80.27
    )

    create_incident(db, {
        "title": "Test Flood",
        "description": "Flood water reported",
        "location": "Chennai",
        "severity": "HIGH",
        "affected_people": 100,
        "status": "REPORTED",
        "latitude": 13.09,
        "longitude": 80.28,
    })

    create_resource(db, {
        "resource_name": "Food Kits",
        "category": "FOOD",
        "quantity": 100,
        "available_quantity": 80,
        "location": "Chennai",
        "status": "AVAILABLE",
        "latitude": 13.10,
        "longitude": 80.29,
    })

    create_shelter(db, {
        "shelter_name": "Test Shelter",
        "location": "Chennai",
        "capacity": 200,
        "occupied_count": 50,
        "status": "OPEN",
        "latitude": 13.11,
        "longitude": 80.30,
    })

    result = collect_agent_map_entities(
        db=db,
        goal="Find emergency facilities",
        summary="Four records found.",
        evidence_status="supported",
    )

    entity_types = {item.entity_type for item in result.map_entities}

    assert entity_types == {
        "incident", "hospital", "resource", "shelter"
    }
    assert len(result.map_entities) == 4


def test_database_ids_are_preserved(db):
    hospital = create_hospital(
        db, "ID Test Hospital", 50, 30, 13.08, 80.27
    )

    result = collect_agent_map_entities(
        db, "Find hospitals", "Hospital found.", "supported"
    )

    hospital_entity = next(
        item for item in result.map_entities
        if item.entity_type == "hospital"
    )

    assert hospital_entity.entity_id == hospital.hospital_id


def test_missing_coordinates_are_not_invented(db):
    create_hospital(
        db, "No Coordinate Hospital", 50, 30
    )

    result = collect_agent_map_entities(
        db, "Find hospitals", "Hospital found.", "supported"
    )

    entity = result.map_entities[0]

    assert entity.latitude is None
    assert entity.longitude is None


def test_incident_severity_is_normalized(db):
    create_incident(db, {
        "title": "Critical Flood",
        "description": "Critical flood alert",
        "location": "Chennai",
        "severity": "CRITICAL",
        "affected_people": 200,
        "status": "REPORTED",
    })

    result = collect_agent_map_entities(
        db, "Find critical incidents", "Incident found.", "supported"
    )

    assert result.map_entities[0].priority == "critical"


def test_empty_database_returns_empty_map(db):
    result = collect_agent_map_entities(
        db, "Find incidents", "No records found.", "not_found"
    )

    assert result.map_entities == []


def test_evidence_source_contains_database_record_id(db):
    hospital = create_hospital(
        db, "Evidence Hospital", 50, 30
    )

    result = collect_agent_map_entities(
        db, "Find hospitals", "Hospital found.", "supported"
    )

    entity = result.map_entities[0]

    assert entity.evidence_source == (
        f"database:hospitals:{hospital.hospital_id}"
    )
