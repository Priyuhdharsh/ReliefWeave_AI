"""Multimodal RAG tests. A fake embedder and extractor are used: no network, LLM or project data."""

import hashlib
import re
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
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
from src.database.models import Attachment, EvidenceChunk, Hospital, Incident
from src.services import attachment_service, evidence_index_service as svc
from src.services.media_analysis import AnalysisUnavailable

DIM = 64


class FakeEmbedder:
    """Bag-of-words hashing embedder: texts sharing words are similar."""

    def __init__(self):
        self.query_calls = 0

    @staticmethod
    def _vec(text):
        vec = np.zeros(DIM, dtype=np.float32)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1.0
        return vec.tolist()

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        self.query_calls += 1
        return self._vec(text)


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


def add_attachment(db, name, media_type, incident_id=None):
    record = Attachment(
        incident_id=incident_id, original_name=name, stored_name=f"{name}-stored", media_type=media_type,
        mime_type="x/y", size_bytes=1, uploaded_by="tester",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def extractor_for(units, note=None):
    return lambda record, title, summary: (units, note)


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def indexed(db):
    """An image, a video and a PDF, each indexed."""
    embedder = FakeEmbedder()
    image = add_attachment(db, "street.jpg", "image")
    video = add_attachment(db, "clip.mp4", "video")
    pdf = add_attachment(db, "report.pdf", "document")
    svc.index_attachment(db, image, "t", embedder, extractor_for([{"text": "Flooded street with stranded families", "locator": "image"}]))
    svc.index_attachment(db, video, "t", embedder, extractor_for([
        {"text": "Rescue boat approaches a flooded house", "locator": "t=2s"},
        {"text": "Medical team treats injured people", "locator": "t=9s"},
    ]))
    svc.index_attachment(db, pdf, "t", embedder, extractor_for([{"text": "Shelter capacity is 300 people at the school camp", "locator": "page 3"}]))
    return db, embedder, image, video, pdf


# ------------------------------------------------------------ indexing

def test_index_stores_chunks_with_embeddings(indexed):
    db, *_ = indexed
    chunks = db.query(EvidenceChunk).all()
    assert len(chunks) == 4
    assert {c.modality for c in chunks} == {"image", "video", "document"}
    assert all(len(np.frombuffer(c.embedding, dtype=np.float32)) == DIM for c in chunks)
    assert all(c.embedding_model == svc.embedding_model_name() for c in chunks)


def test_reindex_replaces_old_chunks(db):
    record = add_attachment(db, "a.pdf", "document")
    embedder = FakeEmbedder()
    svc.index_attachment(db, record, "t", embedder, extractor_for([{"text": "one", "locator": "p1"}, {"text": "two", "locator": "p2"}]))
    result = svc.index_attachment(db, record, "t", embedder, extractor_for([{"text": "three", "locator": "p1"}], note="trimmed"))
    assert result == {"chunks": 1, "note": "trimmed"}
    assert [c.text for c in db.query(EvidenceChunk).all()] == ["three"]


def test_failed_extraction_keeps_existing_index(db):
    record = add_attachment(db, "a.pdf", "document")
    svc.index_attachment(db, record, "t", FakeEmbedder(), extractor_for([{"text": "keep me", "locator": "p1"}]))

    def boom(*_):
        raise AnalysisUnavailable("no model")

    with pytest.raises(AnalysisUnavailable):
        svc.index_attachment(db, record, "t", FakeEmbedder(), boom)
    assert [c.text for c in db.query(EvidenceChunk).all()] == ["keep me"]


def test_blank_units_are_rejected(db):
    record = add_attachment(db, "a.pdf", "document")
    with pytest.raises(ValueError):
        svc.index_attachment(db, record, "t", FakeEmbedder(), extractor_for([{"text": "   ", "locator": "p1"}]))


def test_extractor_receives_incident_title_and_completed_summary(db):
    incident = Incident(title="Flood in Kochi", description="d", location="Kochi")
    db.add(incident)
    db.commit()
    record = add_attachment(db, "a.jpg", "image", incident.incident_id)
    record.analysis_status, record.ai_summary = "completed", "A flooded road"
    db.commit()
    seen = {}

    def spy(rec, title, summary):
        seen.update(title=title, summary=summary)
        return [{"text": "x", "locator": "image"}], None

    svc.index_attachment(db, record, "t", FakeEmbedder(), spy)
    assert seen == {"title": "Flood in Kochi", "summary": "A flooded road"}


def test_remove_index_and_status(indexed):
    db, _, image, *_ = indexed
    status = {row["attachment_id"]: row for row in svc.index_status(db)}
    assert status[image.attachment_id]["chunks"] == 1 and not status[image.attachment_id]["stale"]
    assert svc.remove_index(db, image.attachment_id) == 1
    assert image.attachment_id not in {row["attachment_id"] for row in svc.index_status(db)}


def test_status_flags_chunks_from_another_embedding_model(indexed):
    db, *_ = indexed
    db.query(EvidenceChunk).update({"embedding_model": "other:model"})
    db.commit()
    assert all(row["stale"] for row in svc.index_status(db))


def test_deleting_attachment_removes_its_chunks(indexed):
    db, _, image, *_ = indexed
    with patch.object(attachment_service, "file_path", side_effect=FileNotFoundError):
        assert attachment_service.delete_attachment(db, image.attachment_id)
    assert db.query(EvidenceChunk).filter_by(attachment_id=image.attachment_id).count() == 0
    assert db.query(EvidenceChunk).count() == 3


# -------------------------------------------------------------- search

def test_search_returns_best_match_across_modalities(indexed):
    db, embedder, image, video, pdf = indexed
    top = svc.search(db, "shelter capacity school camp", embedder=embedder)[0]
    assert top["attachment_id"] == pdf.attachment_id and top["modality"] == "document" and top["locator"] == "page 3"
    top = svc.search(db, "medical team injured people", embedder=embedder)[0]
    assert top["attachment_id"] == video.attachment_id and top["locator"] == "t=9s"


def test_search_filters_by_modality_and_incident(indexed):
    db, embedder, *_ = indexed
    hits = svc.search(db, "flooded", modality="video", embedder=embedder, min_score=0)
    assert {h["modality"] for h in hits} == {"video"}
    assert svc.search(db, "flooded", incident_id=999, embedder=embedder, min_score=0) == []


def test_search_respects_top_k_and_min_score(indexed):
    db, embedder, *_ = indexed
    assert len(svc.search(db, "flooded people", top_k=2, embedder=embedder, min_score=0)) == 2
    assert svc.search(db, "zebra xylophone", embedder=embedder) == []


def test_search_validation(indexed):
    db, embedder, *_ = indexed
    with pytest.raises(ValueError):
        svc.search(db, "  ", embedder=embedder)
    with pytest.raises(ValueError):
        svc.search(db, "flood", modality="audio", embedder=embedder)


def test_search_ignores_chunks_from_other_embedding_models(indexed):
    db, embedder, *_ = indexed
    db.query(EvidenceChunk).update({"embedding_model": "other:model"})
    db.commit()
    assert svc.search(db, "flooded", embedder=embedder, min_score=0) == []


def test_empty_index_never_calls_the_embedder(db):
    embedder = FakeEmbedder()
    assert svc.search(db, "flood", embedder=embedder) == []
    assert embedder.query_calls == 0
    with patch.object(svc, "_default_embedder", side_effect=AssertionError("must not be called")):
        assert svc.retrieve_for_goal(db, "flood response") == []


def test_retrieve_for_goal_shapes_hits_as_media_evidence(indexed):
    db, embedder, image, *_ = indexed
    with patch.object(svc, "_default_embedder", return_value=embedder):
        items = svc.retrieve_for_goal(db, "flooded street stranded families")
    assert items and items[0]["status"] == "used" and items[0]["retrieved"] is True
    assert "street.jpg (image)" == items[0]["name"]
    with patch.object(svc, "_default_embedder", return_value=embedder):
        excluded = svc.retrieve_for_goal(db, "flooded street stranded families", {image.attachment_id})
    assert all(i["attachment_id"] != image.attachment_id for i in excluded)


def test_retrieve_for_goal_never_raises(indexed):
    db, *_ = indexed
    with patch.object(svc, "_default_embedder", side_effect=RuntimeError("down")):
        assert svc.retrieve_for_goal(db, "flood") == []


# ----------------------------------------------------------------- api

@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = Session()
    hospital = Hospital(hospital_name="H", total_beds=5, available_beds=1)
    session.add(hospital)
    session.commit()
    for username, role, linked in [("c", "Coordinator", None), ("s", "Stakeholder", None), ("h", "Hospital", hospital.hospital_id)]:
        create_user(session, username, "Passw0rd!Test1", role, hospital_id=linked)
    session.close()
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


def auth(username, role):
    return {"Authorization": f"Bearer {create_access_token(username, role)}"}


def seed_attachment():
    session = Session()
    record = add_attachment(session, "doc.txt", "document")
    attachment_id = record.attachment_id
    session.close()
    return attachment_id


def stored_file_exists():
    return patch.object(attachment_service, "file_path", return_value=MagicMock(is_file=lambda: True))


def test_api_index_requires_permission(client):
    attachment_id = seed_attachment()
    assert client.post(f"/attachments/{attachment_id}/index", headers=auth("s", "Stakeholder")).status_code == 403
    assert client.post(f"/attachments/{attachment_id}/index", headers=auth("h", "Hospital")).status_code == 403


def test_api_index_search_and_remove(client):
    attachment_id = seed_attachment()
    units = [{"text": "Blankets needed at the relief camp", "locator": "section 1"}]
    with stored_file_exists(), \
         patch.object(svc, "extract_index_units", return_value=(units, None)), \
         patch.object(svc, "_default_embedder", return_value=FakeEmbedder()):
        indexed_response = client.post(f"/attachments/{attachment_id}/index", headers=auth("c", "Coordinator"))
    assert indexed_response.status_code == 200 and indexed_response.json()["chunks"] == 1

    with patch.object(svc, "_default_embedder", return_value=FakeEmbedder()):
        found = client.post("/evidence/search", json={"query": "blankets for the relief camp"}, headers=auth("s", "Stakeholder"))
    assert found.status_code == 200
    assert found.json()["results"][0]["locator"] == "section 1"
    assert "unverified" in found.json()["trust"]

    status = client.get("/evidence/index", headers=auth("s", "Stakeholder")).json()
    assert status[0]["chunks"] == 1
    removed = client.delete(f"/attachments/{attachment_id}/index", headers=auth("c", "Coordinator"))
    assert removed.json() == {"removed_chunks": 1}


def test_api_index_error_mapping(client):
    attachment_id = seed_attachment()
    headers = auth("c", "Coordinator")
    with stored_file_exists():
        for error, code in [(AnalysisUnavailable("x"), 503), (ValueError("scanned"), 422), (RuntimeError("x"), 502)]:
            with patch.object(svc, "index_attachment", side_effect=error):
                assert client.post(f"/attachments/{attachment_id}/index", headers=headers).status_code == code
    assert client.post("/attachments/999/index", headers=headers).status_code == 404


def test_api_search_validation(client):
    headers = auth("s", "Stakeholder")
    assert client.post("/evidence/search", json={"query": "ab"}, headers=headers).status_code == 422
    assert client.post("/evidence/search", json={"query": "flood", "modality": "audio"}, headers=headers).status_code == 400
    assert client.post("/evidence/search", json={"query": "flood"}).status_code in (401, 403)


def test_endpoint_adds_retrieved_evidence_to_the_workflow(client):
    captured = {}

    def fake_run(goal, resources, media_evidence=None, graph_context=""):
        captured["media"] = media_evidence
        return {"goal": goal, "final_response": "ok"}

    retrieved = [{"attachment_id": 5, "name": "street.jpg (image)", "media_type": "image", "incident_id": None,
                  "status": "used", "reused_analysis": True, "retrieved": True, "content": "Flooded street", "message": ""}]
    with patch("src.api.main.get_rag_resources", return_value={}), \
         patch("src.services.evidence_index_service.retrieve_for_goal", return_value=retrieved), \
         patch("src.workflows.supervisor_worker.run_supervisor_worker", side_effect=fake_run):
        response = client.post("/emergency/coordinate", headers=auth("c", "Coordinator"),
                               json={"goal": "Coordinate flood response now"})
    assert response.status_code == 200
    assert captured["media"] == retrieved
    assert response.json()["media_evidence"][0]["name"] == "street.jpg (image)"
