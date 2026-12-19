import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api import main as api_main
from src.auth.models import User
from src.auth.security import create_access_token
from src.database.database import Base, get_db
from src.database.models import Hospital, Incident, Resource, Shelter


@pytest.fixture
def api_test_context(monkeypatch):
    """Create an isolated database and authenticated API test client."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    # Import all ORM models before creating the test schema.
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    previous_override = api_main.app.dependency_overrides.get(get_db)
    api_main.app.dependency_overrides[get_db] = override_get_db

    db = TestingSessionLocal()
    try:
        hospital = Hospital(
            hospital_name="Test General Hospital",
            total_beds=100,
            available_beds=35,
            status="AVAILABLE",
            latitude=13.0827,
            longitude=80.2707,
        )
        incident = Incident(
            title="Flooding near test area",
            description="Verified test incident",
            location="Test Chennai Area",
            severity="HIGH",
            affected_people=120,
            status="ACTIVE",
            latitude=13.0604,
            longitude=80.2496,
        )
        resource = Resource(
            resource_name="Drinking Water",
            category="Water",
            quantity=500,
            available_quantity=300,
            location="Test Relief Point",
            status="AVAILABLE",
            latitude=13.0700,
            longitude=80.2600,
        )
        shelter = Shelter(
            shelter_name="Test Community Shelter",
            location="Test Shelter Area",
            capacity=200,
            occupied_count=80,
            status="OPEN",
            latitude=13.0900,
            longitude=80.2800,
        )
        db.add_all([hospital, incident, resource, shelter])
        db.flush()

        coordinator = User(
            username="agent_map_coordinator",
            password_hash="not-used-in-token-auth",
            role="Coordinator",
            is_active=True,
        )
        stakeholder = User(
            username="agent_map_stakeholder",
            password_hash="not-used-in-token-auth",
            role="Stakeholder",
            is_active=True,
        )
        db.add_all([coordinator, stakeholder])
        db.commit()

        coordinator_token = create_access_token(
            coordinator.username, coordinator.role
        )
        stakeholder_token = create_access_token(
            stakeholder.username, stakeholder.role
        )

        expected_ids = {
            "hospital": hospital.hospital_id,
            "incident": incident.incident_id,
            "resource": resource.resource_id,
            "shelter": shelter.shelter_id,
        }
    finally:
        db.close()

    client = TestClient(api_main.app)

    # Keep the real endpoint and database-backed map collector. Only the
    # expensive RAG initialization and Supervisor workflow are mocked.
    from src.workflows import supervisor_worker

    monkeypatch.setattr(api_main, "get_rag_resources", lambda: {"test": True})
    monkeypatch.setattr(
        supervisor_worker,
        "run_supervisor_worker",
        lambda goal, resources: {
            "goal": goal,
            "goal_status": "completed",
            "final_response": "Test supervisor report backed by test evidence.",
            "analysis": "Test analysis",
            "validation_status": "supported",
            "validation_reason": "Test evidence supports the response.",
            "research_results": [{"task": "test", "status": "completed"}],
            "blocked_results": [],
        },
    )

    yield {
        "client": client,
        "coordinator_token": coordinator_token,
        "stakeholder_token": stakeholder_token,
        "expected_ids": expected_ids,
    }

    api_main.app.dependency_overrides.pop(get_db, None)
    if previous_override is not None:
        api_main.app.dependency_overrides[get_db] = previous_override
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_coordinator_receives_successful_agent_map_response(api_test_context):
    client = api_test_context["client"]
    token = api_test_context["coordinator_token"]

    response = client.post(
        "/emergency/coordinate",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "goal": "Coordinate verified flood response resources in Chennai"
        },
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["goal"] == "Coordinate verified flood response resources in Chennai"
    assert payload["goal_status"] == "completed"
    assert payload["validation_status"] == "supported"
    assert payload["final_response"] == (
        "Test supervisor report backed by test evidence."
    )

    map_data = payload["map_data"]
    assert map_data["goal"] == payload["goal"]
    assert map_data["summary"] == payload["final_response"]
    assert map_data["evidence_status"] == "supported"

    entities = map_data["map_entities"]
    assert len(entities) == 4

    actual_ids = {entity["entity_type"]: entity["entity_id"] for entity in entities}
    assert actual_ids == api_test_context["expected_ids"]

    for entity in entities:
        assert entity["name"]
        assert entity["status"]
        assert entity["priority"] in {"critical", "high", "medium", "low"}
        assert entity["evidence_source"].startswith("database:")
        assert entity["latitude"] is not None
        assert entity["longitude"] is not None


def test_stakeholder_cannot_run_emergency_coordination(api_test_context):
    response = api_test_context["client"].post(
        "/emergency/coordinate",
        headers={
            "Authorization": (
                f"Bearer {api_test_context['stakeholder_token']}"
            )
        },
        json={"goal": "Coordinate verified flood response resources"},
    )

    assert response.status_code == 403


def test_emergency_coordination_requires_authentication(api_test_context):
    response = api_test_context["client"].post(
        "/emergency/coordinate",
        json={"goal": "Coordinate verified flood response resources"},
    )

    assert response.status_code == 403 or response.status_code == 401
