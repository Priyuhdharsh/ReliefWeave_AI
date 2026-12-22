"""Multimodal evidence uploads: validation, storage, RBAC and analysis wiring.

Uses an isolated in-memory database and a temporary upload folder. The AI model is
never called; analysis is patched.
"""

import io
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.api.main import app
from src.auth.models import User  # noqa: F401 - register users table
from src.auth.service import create_user
from src.database import models  # noqa: F401 - register operational tables
from src.database.database import Base, get_db
from src.database.models import Incident
from src.services import attachment_service
from src.services.media_analysis import AnalysisUnavailable


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    monkeypatch.setattr(attachment_service, "UPLOAD_DIR", tmp_path / "uploads")

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = override
    client = TestClient(app)

    db = Session()
    incident = Incident(title="Flooded street", description="Water rising", location="Adyar")
    db.add(incident)
    db.commit()
    incident_id = incident.incident_id
    for name, role in (("coord", "Coordinator"), ("hosp", "Hospital"), ("stake", "Stakeholder")):
        hospital_id = None
        if role == "Hospital":
            hosp = models.Hospital(hospital_name="H", total_beds=1, available_beds=1)
            db.add(hosp)
            db.commit()
            hospital_id = hosp.hospital_id
        create_user(db, name, "Password@12345", role, hospital_id=hospital_id)
    db.close()

    headers = {}
    for name, role in (("coord", "Coordinator"), ("hosp", "Hospital"), ("stake", "Stakeholder")):
        token = client.post(
            "/auth/login", json={"username": name, "password": "Password@12345"}
        ).json()["access_token"]
        headers[role] = {"Authorization": f"Bearer {token}"}

    yield client, headers, incident_id, tmp_path / "uploads"

    app.dependency_overrides.clear()
    app.dependency_overrides.update(previous)


def png_bytes():
    out = io.BytesIO()
    Image.new("RGB", (20, 20), "blue").save(out, format="PNG")
    return out.getvalue()


def mp4_bytes():
    return b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


def pdf_bytes():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def docx_bytes():
    from docx import Document

    document = Document()
    document.add_paragraph("Relief camp needs 200 blankets.")
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def upload(client, headers, name, data, **fields):
    return client.post(
        "/attachments", headers=headers, files={"file": (name, data)}, data=fields
    )


@pytest.mark.parametrize(
    "name,data,media",
    [
        ("photo.png", png_bytes(), "image"),
        ("clip.mp4", mp4_bytes(), "video"),
        ("report.pdf", pdf_bytes(), "document"),
        ("plan.docx", docx_bytes(), "document"),
        ("notes.txt", b"Food needed at shelter 3", "document"),
    ],
)
def test_valid_uploads_are_stored(env, name, data, media):
    client, headers, incident_id, folder = env
    response = upload(client, headers["Coordinator"], name, data, incident_id=incident_id)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["media_type"] == media
    assert body["incident_id"] == incident_id
    assert body["uploaded_by"] == "coord"
    assert len(list(folder.iterdir())) == 1

    downloaded = client.get(f"/attachments/{body['attachment_id']}/file", headers=headers["Stakeholder"])
    assert downloaded.status_code == 200
    assert downloaded.content == data
    assert downloaded.headers["x-content-type-options"] == "nosniff"
    assert downloaded.headers["content-disposition"].startswith("attachment")


@pytest.mark.parametrize(
    "name,data",
    [
        ("malware.exe", b"MZ..."),
        ("page.html", b"<script>alert(1)</script>"),
        ("fake.png", b"this is not an image"),
        ("fake.mp4", b"this is not a video"),
        ("fake.pdf", b"not a pdf"),
        ("fake.docx", b"not a docx"),
        ("binary.txt", b"abc\x00def"),
        ("empty.txt", b""),
        ("noextension", b"hello"),
    ],
)
def test_invalid_uploads_are_rejected(env, name, data):
    client, headers, _, folder = env
    response = upload(client, headers["Coordinator"], name, data)
    assert response.status_code == 400, response.text
    assert not folder.exists() or not list(folder.iterdir())


def test_oversized_file_is_rejected(env):
    client, headers, _, folder = env
    too_big = b"a" * (5 * 1024 * 1024 + 1)
    response = upload(client, headers["Coordinator"], "big.txt", too_big)
    assert response.status_code == 400
    assert "too large" in response.json()["detail"].lower()
    assert not folder.exists() or not list(folder.iterdir())


def test_unknown_incident_is_rejected(env):
    client, headers, _, _ = env
    response = upload(client, headers["Coordinator"], "a.txt", b"hi", incident_id=9999)
    assert response.status_code == 400


def test_filename_cannot_escape_upload_folder(env):
    client, headers, _, folder = env
    response = upload(client, headers["Coordinator"], "../../evil.txt", b"hello")
    assert response.status_code == 201
    assert response.json()["original_name"] == "evil.txt"
    stored = list(folder.iterdir())
    assert len(stored) == 1
    assert stored[0].parent == folder


def test_roles_and_permissions(env):
    client, headers, _, _ = env
    # Hospital may upload; Stakeholder may not.
    assert upload(client, headers["Hospital"], "a.txt", b"hi").status_code == 201
    assert upload(client, headers["Stakeholder"], "a.txt", b"hi").status_code == 403
    # No token at all.
    assert client.post("/attachments", files={"file": ("a.txt", b"hi")}).status_code in (401, 403)

    attachment_id = client.get("/attachments", headers=headers["Stakeholder"]).json()[0]["attachment_id"]
    # Stakeholder can read, but cannot analyze or delete.
    assert client.get(f"/attachments/{attachment_id}", headers=headers["Stakeholder"]).status_code == 200
    assert client.post(f"/attachments/{attachment_id}/analyze", headers=headers["Stakeholder"]).status_code == 403
    assert client.post(f"/attachments/{attachment_id}/analyze", headers=headers["Hospital"]).status_code == 403
    assert client.delete(f"/attachments/{attachment_id}", headers=headers["Hospital"]).status_code == 403


def test_list_filters_by_incident(env):
    client, headers, incident_id, _ = env
    upload(client, headers["Coordinator"], "a.txt", b"one", incident_id=incident_id)
    upload(client, headers["Coordinator"], "b.txt", b"two")
    linked = client.get(f"/attachments?incident_id={incident_id}", headers=headers["Coordinator"]).json()
    assert [item["original_name"] for item in linked] == ["a.txt"]
    assert len(client.get("/attachments", headers=headers["Coordinator"]).json()) == 2


def test_analysis_success_and_failure_are_recorded(env):
    client, headers, incident_id, _ = env
    attachment_id = upload(
        client, headers["Coordinator"], "photo.png", png_bytes(), incident_id=incident_id
    ).json()["attachment_id"]

    with patch("src.services.media_analysis.analyze_attachment", return_value="Flooding visible") as mocked:
        result = client.post(f"/attachments/{attachment_id}/analyze", headers=headers["Coordinator"])
    assert result.status_code == 200
    assert result.json()["analysis_status"] == "completed"
    assert result.json()["ai_summary"] == "Flooding visible"
    assert mocked.call_args.args[1] == "Flooded street"

    with patch("src.services.media_analysis.analyze_attachment", side_effect=RuntimeError("secret internals")):
        result = client.post(f"/attachments/{attachment_id}/analyze", headers=headers["Coordinator"])
    assert result.json()["analysis_status"] == "failed"
    assert "secret internals" not in result.text

    with patch("src.services.media_analysis.analyze_attachment", side_effect=AnalysisUnavailable("needs OpenCV")):
        result = client.post(f"/attachments/{attachment_id}/analyze", headers=headers["Coordinator"])
    assert result.json()["analysis_status"] == "unavailable"


def test_delete_removes_record_and_file(env):
    client, headers, _, folder = env
    attachment_id = upload(client, headers["Coordinator"], "a.txt", b"hi").json()["attachment_id"]
    assert len(list(folder.iterdir())) == 1
    assert client.delete(f"/attachments/{attachment_id}", headers=headers["Coordinator"]).status_code == 200
    assert list(folder.iterdir()) == []
    assert client.get(f"/attachments/{attachment_id}", headers=headers["Coordinator"]).status_code == 404
    assert client.delete(f"/attachments/{attachment_id}", headers=headers["Coordinator"]).status_code == 404


def test_video_analysis_reports_unavailable_without_opencv(tmp_path):
    try:
        import cv2  # noqa: F401
        pytest.skip("OpenCV is installed")
    except ImportError:
        pass
    from src.services.media_analysis import _extract_video_frames

    with pytest.raises(AnalysisUnavailable):
        _extract_video_frames(tmp_path / "x.mp4")
