"""Batch 7: FastAPI integration tests with JWT authentication and RBAC.

All tests use an isolated in-memory SQLite database. No project database data
is created, changed, or deleted by this test module.
"""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api.main import app
from src.database.database import Base, get_db
from src.database import models  # noqa: F401 - register operational tables
from src.database.models import Hospital
from src.auth.models import User  # noqa: F401 - register users table
from src.auth.service import create_user
from src.auth.security import create_access_token

from unittest.mock import patch
# ---------------------------------------------------------
# ISOLATED TEST DATABASE
# ---------------------------------------------------------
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

Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def create_test_users_and_tokens():
    """Create test-only users and obtain JWTs through the real login API."""
    db = TestingSessionLocal()
    try:
        # Create a hospital record and bind the test Hospital user to it.
        owned_hospital = Hospital(
            hospital_name="Hospital User Own Facility",
            total_beds=50,
            available_beds=40,
        )
        db.add(owned_hospital)
        db.commit()
        db.refresh(owned_hospital)

        # Store the ID while the database session is still open.
        owned_hospital_id = owned_hospital.hospital_id

        test_users = [
            ("test_coordinator", "CoordinatorTest@123", "Coordinator", None),
            ("test_hospital", "HospitalTest@123", "Hospital", owned_hospital_id),
            ("test_stakeholder", "StakeholderTest@123", "Stakeholder", None),
        ]

        for username, password, role, hospital_id in test_users:
            create_user(db, username, password, role, hospital_id=hospital_id)

    finally:
        db.close()

    tokens = {}
    for username, password, role, _hospital_id in test_users:
        response = client.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        assert response.status_code == 200, response.text

        result = response.json()
        assert result["token_type"].lower() == "bearer"
        assert result["role"] == role
        tokens[role] = result["access_token"]

    print("Authentication and JWT login: PASSED")
    return tokens, owned_hospital_id


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def run_tests():
    try:
        tokens, hospital_user_hospital_id = create_test_users_and_tokens()
        coordinator_headers = auth_headers(tokens["Coordinator"])
        hospital_headers = auth_headers(tokens["Hospital"])
        stakeholder_headers = auth_headers(tokens["Stakeholder"])

        # Health check remains public (no Authorization header).
        response = client.get("/health")
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "healthy"
        print("Public health endpoint: PASSED")

        # Authenticated identity endpoint.
        response = client.get("/auth/me", headers=coordinator_headers)
        assert response.status_code == 200, response.text
        assert response.json()["username"] == "test_coordinator"
        assert response.json()["role"] == "Coordinator"
        print("Authenticated current-user endpoint: PASSED")

        # Requests without a token must be rejected by protected endpoints.
        response = client.get("/hospitals")
        assert response.status_code == 401, response.text
        print("Unauthenticated protected endpoint rejection: PASSED")

        # Invalid JWT must be rejected.
        response = client.get(
            "/auth/me",
            headers=auth_headers("this.is.not-a-valid-jwt"),
        )
        assert response.status_code == 401, response.text
        print("Invalid JWT rejection: PASSED")

        # Expired JWT must be rejected. Generate a token that expired one minute ago.
        expired_token = create_access_token(
            subject="test_coordinator",
            role="Coordinator",
            expires_minutes=-1,
        )
        response = client.get(
            "/auth/me",
            headers=auth_headers(expired_token),
        )
        assert response.status_code == 401, response.text
        print("Expired JWT rejection: PASSED")

        # A token must stop working immediately when its user is deactivated.
        db = TestingSessionLocal()
        try:
            coordinator_user = (
                db.query(User)
                .filter(User.username == "test_coordinator")
                .first()
            )
            coordinator_user.is_active = False
            db.commit()
        finally:
            db.close()

        response = client.get("/auth/me", headers=coordinator_headers)
        assert response.status_code == 401, response.text

        db = TestingSessionLocal()
        try:
            coordinator_user = (
                db.query(User)
                .filter(User.username == "test_coordinator")
                .first()
            )
            coordinator_user.is_active = True
            db.commit()
        finally:
            db.close()
        print("Inactive user token rejection: PASSED")

        # A role change must invalidate tokens issued with the previous role.
        db = TestingSessionLocal()
        try:
            coordinator_user = (
                db.query(User)
                .filter(User.username == "test_coordinator")
                .first()
            )
            coordinator_user.role = "Stakeholder"
            db.commit()
        finally:
            db.close()

        response = client.get("/auth/me", headers=coordinator_headers)
        assert response.status_code == 401, response.text

        db = TestingSessionLocal()
        try:
            coordinator_user = (
                db.query(User)
                .filter(User.username == "test_coordinator")
                .first()
            )
            coordinator_user.role = "Coordinator"
            db.commit()
        finally:
            db.close()
        print("Role change invalidates old JWT: PASSED")

        # Unexpected internal errors must not leak details to API clients.
        with patch(
            "src.api.main.get_rag_resources",
            side_effect=RuntimeError("SECRET_INTERNAL_DATABASE_PATH"),
        ):
            response = client.post(
                "/emergency/coordinate",
                headers=coordinator_headers,
                json={
                    "goal": "Coordinate emergency response for flood victims"
                },
            )

        assert response.status_code == 500, response.text

        response_data = response.json()
        assert response_data["detail"] == (
            "Emergency coordination failed. Please try again later."
        )
        assert "SECRET_INTERNAL_DATABASE_PATH" not in response.text

        print("Emergency coordination error handling: PASSED")

        # Hospital API: create, list, get, update, capacity update, summary, delete.
        response = client.post(
            "/hospital",
            headers=coordinator_headers,
            json={
                "hospital_name": "API Test Hospital",
                "total_beds": 100,
                "available_beds": 80,
            },
        )
        assert response.status_code == 201, response.text
        hospital_id = response.json()["hospital_id"]

        assert client.get(
            "/hospitals", headers=coordinator_headers).status_code == 200
        assert client.get(
            f"/hospital/{hospital_id}", headers=coordinator_headers
        ).status_code == 200

        # Hospital users can see only their assigned hospital.
        own_hospital_response = client.get(
            f"/hospital/{hospital_user_hospital_id}",
            headers=hospital_headers,
        )
        assert own_hospital_response.status_code == 200, own_hospital_response.text

        hospital_list_response = client.get(
            "/hospitals", headers=hospital_headers)
        assert hospital_list_response.status_code == 200, hospital_list_response.text
        assert len(hospital_list_response.json()) == 1
        assert hospital_list_response.json(
        )[0]["hospital_id"] == hospital_user_hospital_id

        other_hospital_response = client.get(
            f"/hospital/{hospital_id}",
            headers=hospital_headers,
        )
        assert other_hospital_response.status_code == 404, other_hospital_response.text

        other_update_response = client.patch(
            f"/hospital/{hospital_id}",
            headers=hospital_headers,
            json={"status": "COMPROMISED"},
        )
        assert other_update_response.status_code == 404, other_update_response.text

        other_capacity_response = client.patch(
            "/hospital/capacity",
            headers=hospital_headers,
            json={"hospital_id": hospital_id, "available_beds": 1},
        )
        assert other_capacity_response.status_code == 404, other_capacity_response.text

        own_update_response = client.patch(
            f"/hospital/{hospital_user_hospital_id}",
            headers=hospital_headers,
            json={"status": "BUSY"},
        )
        assert own_update_response.status_code == 200, own_update_response.text

        own_capacity_response = client.patch(
            "/hospital/capacity",
            headers=hospital_headers,
            json={"hospital_id": hospital_user_hospital_id, "available_beds": 35},
        )
        assert own_capacity_response.status_code == 200, own_capacity_response.text

        hospital_create_response = client.post(
            "/hospital",
            headers=hospital_headers,
            json={"hospital_name": "Not Allowed",
                  "total_beds": 10, "available_beds": 5},
        )
        assert hospital_create_response.status_code == 403, hospital_create_response.text

        hospital_delete_response = client.delete(
            f"/hospital/{hospital_user_hospital_id}",
            headers=hospital_headers,
        )
        assert hospital_delete_response.status_code == 403, hospital_delete_response.text

        stakeholder_hospital_delete_response = client.delete(
            f"/hospital/{hospital_user_hospital_id}",
            headers=stakeholder_headers,
        )
        assert stakeholder_hospital_delete_response.status_code == 403, (
            stakeholder_hospital_delete_response.text
        )

        print("Hospital data ownership isolation: PASSED")

        response = client.patch(
            f"/hospital/{hospital_id}",
            headers=coordinator_headers,
            json={"status": "BUSY"},
        )
        assert response.status_code == 200, response.text

        response = client.patch(
            "/hospital/capacity",
            headers=coordinator_headers,
            json={"hospital_id": hospital_id, "available_beds": 70},
        )
        assert response.status_code == 200, response.text
        assert client.get(
            "/hospitals/summary", headers=coordinator_headers
        ).status_code == 200

        response = client.delete(
            f"/hospital/{hospital_id}", headers=coordinator_headers
        )
        assert response.status_code == 200, response.text
        print("Hospital API CRUD: PASSED")

        # Incident API.
        response = client.post(
            "/incidents",
            headers=coordinator_headers,
            json={
                "title": "Heavy rainfall",
                "description": "Flooding reported after heavy rainfall.",
                "location": "Chennai",
                "severity": "HIGH",
                "affected_people": 120,
                "status": "REPORTED",
            },
        )
        assert response.status_code == 201, response.text
        incident_id = response.json()["incident_id"]

        assert client.get(
            "/incidents", headers=coordinator_headers).status_code == 200
        assert client.get(
            f"/incidents/{incident_id}", headers=coordinator_headers
        ).status_code == 200

        response = client.patch(
            f"/incidents/{incident_id}",
            headers=coordinator_headers,
            json={"status": "VERIFIED"},
        )
        assert response.status_code == 200, response.text

        for role_name, role_headers in (
            ("Hospital", hospital_headers),
            ("Stakeholder", stakeholder_headers),
        ):
            forbidden_delete = client.delete(
                f"/incidents/{incident_id}", headers=role_headers
            )
            assert forbidden_delete.status_code == 403, (
                f"{role_name} must not delete incidents: {forbidden_delete.text}"
            )

        response = client.delete(
            f"/incidents/{incident_id}", headers=coordinator_headers
        )
        assert response.status_code == 200, response.text
        print("Incident API CRUD: PASSED")

        # Resource API.
        response = client.post(
            "/resources",
            headers=coordinator_headers,
            json={
                "resource_name": "Food Kits",
                "category": "FOOD",
                "quantity": 100,
                "available_quantity": 80,
                "location": "Chennai",
                "status": "AVAILABLE",
            },
        )
        assert response.status_code == 201, response.text
        resource_id = response.json()["resource_id"]

        assert client.get(
            "/resources", headers=coordinator_headers).status_code == 200
        assert client.get(
            f"/resources/{resource_id}", headers=coordinator_headers
        ).status_code == 200

        response = client.patch(
            f"/resources/{resource_id}",
            headers=coordinator_headers,
            json={"available_quantity": 60},
        )
        assert response.status_code == 200, response.text

        for role_name, role_headers in (
            ("Hospital", hospital_headers),
            ("Stakeholder", stakeholder_headers),
        ):
            forbidden_delete = client.delete(
                f"/resources/{resource_id}", headers=role_headers
            )
            assert forbidden_delete.status_code == 403, (
                f"{role_name} must not delete resources: {forbidden_delete.text}"
            )

        response = client.delete(
            f"/resources/{resource_id}", headers=coordinator_headers
        )
        assert response.status_code == 200, response.text
        print("Resource API CRUD: PASSED")

        # Shelter API.
        response = client.post(
            "/shelters",
            headers=coordinator_headers,
            json={
                "shelter_name": "Relief Centre",
                "location": "Chennai",
                "capacity": 200,
                "occupied_count": 50,
                "status": "OPEN",
            },
        )
        assert response.status_code == 201, response.text
        shelter_id = response.json()["shelter_id"]

        assert client.get(
            "/shelters", headers=coordinator_headers).status_code == 200
        assert client.get(
            f"/shelters/{shelter_id}", headers=coordinator_headers
        ).status_code == 200

        response = client.patch(
            f"/shelters/{shelter_id}",
            headers=coordinator_headers,
            json={"occupied_count": 70},
        )
        assert response.status_code == 200, response.text

        for role_name, role_headers in (
            ("Hospital", hospital_headers),
            ("Stakeholder", stakeholder_headers),
        ):
            forbidden_delete = client.delete(
                f"/shelters/{shelter_id}", headers=role_headers
            )
            assert forbidden_delete.status_code == 403, (
                f"{role_name} must not delete shelters: {forbidden_delete.text}"
            )

        response = client.delete(
            f"/shelters/{shelter_id}", headers=coordinator_headers
        )
        assert response.status_code == 200, response.text
        print("Shelter API CRUD: PASSED")
        print("Delete permission boundaries (Coordinator only): PASSED")

        # Validation and not-found behaviour.
        response = client.post(
            "/hospital",
            headers=coordinator_headers,
            json={
                "hospital_name": "Invalid Hospital",
                "total_beds": 10,
                "available_beds": 20,
            },
        )
        assert response.status_code == 400, response.text

        response = client.get("/hospital/999999", headers=coordinator_headers)
        assert response.status_code == 404, response.text
        print("API validation and 404 handling: PASSED")

        # RBAC: Hospital can read incidents but cannot create them.
        response = client.get("/incidents", headers=hospital_headers)
        assert response.status_code == 200, response.text

        response = client.post(
            "/incidents",
            headers=hospital_headers,
            json={
                "title": "Hospital forbidden incident",
                "description": "This write must be rejected.",
                "location": "Chennai",
                "severity": "LOW",
                "affected_people": 1,
                "status": "REPORTED",
            },
        )
        assert response.status_code == 403, response.text

        # RBAC: Stakeholder can read resources but cannot create them.
        response = client.get("/resources", headers=stakeholder_headers)
        assert response.status_code == 200, response.text

        response = client.post(
            "/resources",
            headers=stakeholder_headers,
            json={
                "resource_name": "Forbidden Resource",
                "category": "FOOD",
                "quantity": 10,
                "available_quantity": 10,
                "location": "Chennai",
                "status": "AVAILABLE",
            },
        )
        assert response.status_code == 403, response.text

        # Stakeholder must not be able to create or modify a hospital.
        response = client.post(
            "/hospital",
            headers=stakeholder_headers,
            json={
                "hospital_name": "Forbidden Hospital",
                "total_beds": 10,
                "available_beds": 5,
            },
        )
        assert response.status_code == 403, response.text
        print("Role-based access control (403 restrictions): PASSED")

        print(
            "\nALL BATCH 7 + 8A + 8B + 9 API SECURITY TESTS PASSED")

    finally:
        app.dependency_overrides.pop(get_db, None)
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


if __name__ == "__main__":
    run_tests()
