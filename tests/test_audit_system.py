"""Audit log, human review and system status tests (isolated in-memory database)."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api.main import app
from src.auth.models import User  # noqa: F401
from src.auth.security import create_access_token
from src.auth.service import create_user
from src.database import models  # noqa: F401
from src.database.database import Base, get_db
from src.database.models import AuditLog, Hospital

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = Session()
    hospital = Hospital(hospital_name="H", total_beds=5, available_beds=1)
    db.add(hospital)
    db.commit()
    for name, role, linked in [("coord", "Coordinator", None), ("stake", "Stakeholder", None), ("hosp", "Hospital", hospital.hospital_id)]:
        create_user(db, name, "Passw0rd!Test1", role, hospital_id=linked)
    db.close()
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


def auth(name, role):
    return {"Authorization": f"Bearer {create_access_token(name, role)}"}


def entries():
    db = Session()
    try:
        return db.query(AuditLog).order_by(AuditLog.audit_id).all()
    finally:
        db.close()


def test_login_success_and_failure_are_audited(client):
    assert client.post("/auth/login", json={"username": "coord", "password": "Passw0rd!Test1"}).status_code == 200
    assert client.post("/auth/login", json={"username": "coord", "password": "wrong-password"}).status_code == 401
    assert [(e.action, e.username, e.status_code) for e in entries()] == [("login", "coord", 200), ("login.failed", "coord", 401)]


def test_write_requests_are_audited_with_user_and_status(client):
    body = {"title": "Flood", "description": "Water rising", "location": "Kochi", "severity": "HIGH", "affected_people": 5}
    assert client.post("/incidents", json=body, headers=auth("coord", "Coordinator")).status_code == 201
    entry = entries()[-1]
    assert (entry.action, entry.username, entry.role, entry.method, entry.path, entry.status_code) == (
        "request", "coord", "Coordinator", "POST", "/incidents", 201)


def test_denied_writes_are_audited_and_reads_are_not(client):
    client.get("/incidents", headers=auth("stake", "Stakeholder"))
    assert entries() == []
    assert client.delete("/incidents/1", headers=auth("stake", "Stakeholder")).status_code == 403
    assert entries()[-1].status_code == 403 and entries()[-1].username == "stake"


def test_audit_failure_never_breaks_a_request(client):
    with patch("src.services.audit_service.record", side_effect=RuntimeError("db down")):
        assert client.get("/health").status_code == 200
        body = {"title": "Flood", "description": "Water rising", "location": "Kochi", "severity": "HIGH", "affected_people": 5}
        assert client.post("/incidents", json=body, headers=auth("coord", "Coordinator")).status_code == 201


def test_audit_endpoint_is_coordinator_only_and_filters(client):
    client.delete("/incidents/1", headers=auth("stake", "Stakeholder"))
    assert client.get("/audit", headers=auth("stake", "Stakeholder")).status_code == 403
    assert client.get("/audit", headers=auth("hosp", "Hospital")).status_code == 403
    rows = client.get("/audit?username=stake", headers=auth("coord", "Coordinator")).json()
    assert rows and all(r["username"] == "stake" for r in rows)
    assert client.get("/audit?username=nobody", headers=auth("coord", "Coordinator")).json() == []


def test_review_records_the_decision(client):
    response = client.post("/emergency/review", json={"goal": "Deploy boats to T Nagar", "decision": "approved", "note": "ok"},
                           headers=auth("coord", "Coordinator"))
    assert response.status_code == 200
    rows = client.get("/audit?action=recommendation.approved", headers=auth("coord", "Coordinator")).json()
    assert len(rows) == 1 and "Deploy boats" in rows[0]["detail"] and rows[0]["username"] == "coord"
    assert len([e for e in entries() if e.path == "/emergency/review"]) == 1  # not double-logged


def test_review_validation_and_permissions(client):
    headers = auth("coord", "Coordinator")
    assert client.post("/emergency/review", json={"goal": "Deploy boats", "decision": "maybe"}, headers=headers).status_code == 422
    assert client.post("/emergency/review", json={"goal": "Deploy boats", "decision": "approved"}, headers=auth("stake", "Stakeholder")).status_code == 403


def test_system_status_hides_secrets_and_is_coordinator_only(client, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-super-secret")
    assert client.get("/system/status", headers=auth("stake", "Stakeholder")).status_code == 403
    response = client.get("/system/status", headers=auth("coord", "Coordinator"))
    assert response.status_code == 200
    body = response.json()
    assert body["llm"]["api_key_configured"] is True and "sk-super-secret" not in response.text
    assert body["data"]["hospitals"] == 1
    assert {t["name"] for t in body["mcp"]["catalog"]} >= {"search_emergency_knowledge"}


def test_my_permissions(client):
    body = client.get("/me/permissions", headers=auth("stake", "Stakeholder")).json()
    assert body["role"] == "Stakeholder" and "ai:use" not in body["permissions"]


def test_startup_creates_missing_tables():
    fresh = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with patch("src.database.database.engine", fresh):
        with TestClient(app):
            pass
    from sqlalchemy import inspect
    assert {"audit_logs", "evidence_chunks"} <= set(inspect(fresh).get_table_names())
