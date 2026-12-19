
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from src.services.agent_evidence_service import (
    collect_operational_evidence,
    _calculate_relevance,
    _format_value,
)


@pytest.fixture
def db():
    """A lightweight placeholder for the SQLAlchemy session."""
    return object()


@pytest.fixture
def sample_records():
    incident = SimpleNamespace(
        incident_id=1,
        title="Chennai Flood",
        description="Heavy rainfall caused severe flooding",
        location="Chennai",
        severity="HIGH",
        affected_people=500,
        status="ACTIVE",
        created_at=datetime(2026, 12, 18),
        latitude=13.08,
        longitude=80.27,
    )

    hospital = SimpleNamespace(
        hospital_id=2,
        hospital_name="Chennai General Hospital",
        total_beds=200,
        available_beds=40,
        status="ACTIVE",
        latitude=13.09,
        longitude=80.28,
    )

    resource = SimpleNamespace(
        resource_id=3,
        resource_name="Food Kits",
        category="FOOD",
        quantity=100,
        available_quantity=75,
        location="Chennai",
        status="AVAILABLE",
        created_at=datetime(2026, 12, 18),
        latitude=13.10,
        longitude=80.29,
    )

    shelter = SimpleNamespace(
        shelter_id=4,
        shelter_name="Flood Relief Shelter",
        location="Chennai",
        capacity=300,
        occupied_count=120,
        status="OPEN",
        created_at=datetime(2026, 12, 18),
        latitude=13.11,
        longitude=80.30,
    )

    return incident, hospital, resource, shelter


def test_retrieves_relevant_incident_evidence(db, sample_records):
    incident, _, _, _ = sample_records

    with (
        patch(
            "src.services.agent_evidence_service.get_all_incidents",
            return_value=[incident],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_hospitals",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_resources",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_shelters",
            return_value=[],
        ),
    ):
        results = collect_operational_evidence(
            db,
            query="Chennai flood",
        )

    assert len(results) == 1
    assert results[0]["source"] == "database:incident:1"
    assert "Chennai Flood" in results[0]["content"]
    assert results[0]["score"] > 0


def test_retrieves_all_four_evidence_types(db, sample_records):
    incident, hospital, resource, shelter = sample_records

    with (
        patch(
            "src.services.agent_evidence_service.get_all_incidents",
            return_value=[incident],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_hospitals",
            return_value=[hospital],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_resources",
            return_value=[resource],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_shelters",
            return_value=[shelter],
        ),
    ):
        results = collect_operational_evidence(
            db,
            query="Chennai",
        )

    sources = {item["source"] for item in results}

    assert sources == {
        "database:incident:1",
        "database:hospital:2",
        "database:resource:3",
        "database:shelter:4",
    }


def test_evidence_has_expected_structure(db, sample_records):
    incident, _, _, _ = sample_records

    with (
        patch(
            "src.services.agent_evidence_service.get_all_incidents",
            return_value=[incident],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_hospitals",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_resources",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_shelters",
            return_value=[],
        ),
    ):
        results = collect_operational_evidence(
            db,
            query="flood",
        )

    evidence = results[0]

    assert set(evidence.keys()) == {
        "content",
        "source",
        "score",
    }
    assert isinstance(evidence["content"], str)
    assert isinstance(evidence["source"], str)
    assert isinstance(evidence["score"], float)


def test_unrelated_records_are_not_returned(db, sample_records):
    incident, _, _, _ = sample_records

    with (
        patch(
            "src.services.agent_evidence_service.get_all_incidents",
            return_value=[incident],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_hospitals",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_resources",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_shelters",
            return_value=[],
        ),
    ):
        results = collect_operational_evidence(
            db,
            query="earthquake",
        )

    assert results == []


def test_top_k_limits_results(db, sample_records):
    incident, _, resource, shelter = sample_records

    with (
        patch(
            "src.services.agent_evidence_service.get_all_incidents",
            return_value=[incident],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_hospitals",
            return_value=[],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_resources",
            return_value=[resource],
        ),
        patch(
            "src.services.agent_evidence_service.get_all_shelters",
            return_value=[shelter],
        ),
    ):
        results = collect_operational_evidence(
            db,
            query="Chennai",
            top_k=2,
        )

    assert len(results) == 2


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_rejects_invalid_query(db, query):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        collect_operational_evidence(db, query=query)


@pytest.mark.parametrize(
    "top_k",
    [
        0,
        -1,
        101,
        1.5,
        "10",
        True,
    ],
)
def test_rejects_invalid_top_k(db, top_k):
    with pytest.raises(ValueError, match="top_k must be between 1 and 100"):
        collect_operational_evidence(
            db,
            query="Chennai flood",
            top_k=top_k,
        )


def test_calculates_keyword_relevance():
    score = _calculate_relevance(
        query="Chennai flood",
        content="Chennai flood emergency response",
    )

    assert score == 1.0


def test_formats_none_value():
    assert _format_value(None) == "Not recorded"


def test_formats_datetime_value():
    value = datetime(2026, 12, 18)

    assert _format_value(value) == "2026-12-18T00:00:00"
