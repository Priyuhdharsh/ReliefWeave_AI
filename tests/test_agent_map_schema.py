
import pytest
from pydantic import ValidationError

from src.schemas.agent_map_schema import (
    AgentMapEntity,
    AgentMapResponse,
)


def test_valid_hospital_map_entity():
    entity = AgentMapEntity(
        entity_type="hospital",
        entity_id=1,
        name="Test Hospital",
        latitude=13.0827,
        longitude=80.2707,
        status="AVAILABLE",
        priority="high",
        evidence_source="database:hospitals",
    )

    assert entity.entity_id == 1
    assert entity.latitude == 13.0827


def test_entity_without_coordinates_is_valid():
    entity = AgentMapEntity(
        entity_type="incident",
        entity_id=2,
        name="Test Incident",
        status="REPORTED",
        priority="critical",
        evidence_source="database:incidents",
    )

    assert entity.latitude is None
    assert entity.longitude is None


def test_rejects_only_one_coordinate():
    with pytest.raises(ValidationError):
        AgentMapEntity(
            entity_type="incident",
            entity_id=2,
            name="Test Incident",
            latitude=13.0827,
            status="REPORTED",
            priority="high",
            evidence_source="database:incidents",
        )


def test_rejects_invalid_latitude():
    with pytest.raises(ValidationError):
        AgentMapEntity(
            entity_type="incident",
            entity_id=2,
            name="Test Incident",
            latitude=100,
            longitude=80,
            status="REPORTED",
            priority="high",
            evidence_source="database:incidents",
        )


def test_rejects_invalid_entity_type():
    with pytest.raises(ValidationError):
        AgentMapEntity(
            entity_type="school",
            entity_id=2,
            name="Test",
            status="OPEN",
            priority="low",
            evidence_source="database",
        )


def test_agent_map_response():
    response = AgentMapResponse(
        goal="Find nearby hospitals",
        summary="One hospital identified.",
        evidence_status="supported",
        map_entities=[
            {
                "entity_type": "hospital",
                "entity_id": 1,
                "name": "Test Hospital",
                "latitude": 13.0827,
                "longitude": 80.2707,
                "status": "AVAILABLE",
                "priority": "high",
                "evidence_source": "database:hospitals",
            }
        ],
    )

    assert len(response.map_entities) == 1
    assert response.map_entities[0].entity_type == "hospital"


def test_empty_map_entities_are_allowed():
    response = AgentMapResponse(
        goal="Find flood incidents",
        summary="No verified incidents found.",
        evidence_status="not_found",
    )

    assert response.map_entities == []


def test_rejects_unknown_response_fields():
    with pytest.raises(ValidationError):
        AgentMapResponse(
            goal="Test",
            summary="Test",
            evidence_status="not_found",
            unknown_field="unexpected",
        )
