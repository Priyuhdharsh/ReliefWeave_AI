"""Knowledge graph and Graph RAG tests. No network, LLM or project database used."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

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
from src.database.models import Hospital, Incident, Resource, Shelter
from src.knowledge_graph import builder, graph_rag
from src.services import knowledge_graph_service as service


def make_records():
    incidents = [
        SimpleNamespace(
            incident_id=1, title="Flood in Kochi", description="Families need food and drinking water",
            location="Kochi", severity="HIGH", affected_people=1200, status="VERIFIED",
            latitude=9.9312, longitude=76.2673,
        ),
        SimpleNamespace(
            incident_id=2, title="Landslide in Wayanad", description="Injured people need medical care",
            location="Wayanad", severity="CRITICAL", affected_people=80, status="REPORTED",
            latitude=11.6854, longitude=76.1320,
        ),
    ]
    hospitals = [
        SimpleNamespace(hospital_id=1, hospital_name="Kochi General Hospital", total_beds=100,
                        available_beds=30, status="AVAILABLE", latitude=9.95, longitude=76.28),
        SimpleNamespace(hospital_id=2, hospital_name="Wayanad District Hospital", total_beds=60,
                        available_beds=5, status="AVAILABLE", latitude=11.70, longitude=76.14),
    ]
    shelters = [
        SimpleNamespace(shelter_id=1, shelter_name="St Mary School Camp", location="Kochi", capacity=300,
                        occupied_count=120, status="OPEN", latitude=9.94, longitude=76.27),
    ]
    resources = [
        SimpleNamespace(resource_id=1, resource_name="Rice Packs", category="Food", quantity=500,
                        available_quantity=400, location="Kochi", status="AVAILABLE",
                        latitude=9.93, longitude=76.26),
    ]
    attachments = [
        SimpleNamespace(attachment_id=7, incident_id=1, original_name="flood.jpg", media_type="image",
                        analysis_status="completed", ai_summary="Street under about one metre of water."),
        SimpleNamespace(attachment_id=8, incident_id=None, original_name="orphan.jpg", media_type="image",
                        analysis_status="not_analyzed", ai_summary=None),
    ]
    documents = [
        {"source": "Food_assistance", "text": "Food assistance is provided to families affected by floods."},
        {"source": "medical_assistance", "text": "Medical assistance reaches injured people through hospitals."},
    ]
    return dict(incidents=incidents, hospitals=hospitals, shelters=shelters,
                resources=resources, attachments=attachments, documents=documents)


@pytest.fixture()
def graph():
    return builder.build_graph_from_records(**make_records())


# ---------------------------------------------------------------- builder

def test_detect_categories():
    assert builder.detect_categories("Need food and drinking water") == ["food", "water"]
    assert builder.detect_categories("") == []
    assert builder.detect_categories("nothing relevant") == []


def test_haversine_known_distance():
    assert builder.haversine_km(9.9312, 76.2673, 9.9312, 76.2673) == 0
    assert 190 < builder.haversine_km(9.9312, 76.2673, 11.6854, 76.1320) < 200


def test_graph_contains_all_entity_types(graph):
    types = {data["node_type"] for _, data in graph.nodes(data=True)}
    assert types == {"incident", "hospital", "shelter", "resource", "location", "category", "evidence", "document"}


def test_incident_is_linked_to_nearby_facilities_only(graph):
    near = {(s, t) for s, t, d in graph.edges(data=True) if d["relation"] == "NEAR"}
    assert ("incident:1", "hospital:1") in near
    assert ("incident:1", "hospital:2") not in near  # ~190 km away
    assert ("incident:2", "hospital:2") in near
    distance = graph.edges["incident:1", "hospital:1", "NEAR"]["distance_km"]
    assert 0 < distance < 5


def test_shared_location_and_need_edges(graph):
    assert graph.has_edge("incident:1", "location:kochi", key="LOCATED_IN")
    assert graph.has_edge("shelter:1", "location:kochi", key="LOCATED_IN")
    assert graph.has_edge("incident:1", "category:food", key="NEEDS")
    assert graph.has_edge("incident:2", "category:medical", key="NEEDS")
    assert graph.has_edge("resource:1", "category:food", key="PROVIDES")
    assert graph.has_edge("document:food_assistance", "category:food", key="COVERS")


def test_evidence_only_linked_when_incident_exists(graph):
    assert graph.has_edge("incident:1", "evidence:7", key="HAS_EVIDENCE")
    assert "evidence:8" not in graph
    assert "unverified" in graph.nodes["evidence:7"]["summary"]


def test_records_without_coordinates_do_not_break_build():
    records = make_records()
    for item in records["incidents"] + records["hospitals"]:
        item.latitude = item.longitude = None
    built = builder.build_graph_from_records(**records)
    assert not any(d["relation"] == "NEAR" for _, _, d in built.edges(data=True))


def test_max_near_per_type_is_respected():
    records = make_records()
    for number in range(2, 8):
        records["hospitals"].append(SimpleNamespace(
            hospital_id=10 + number, hospital_name=f"Extra {number}", total_beds=10, available_beds=1,
            status="AVAILABLE", latitude=9.93 + number * 0.001, longitude=76.27))
    built = builder.build_graph_from_records(**records, max_near_per_type=2)
    near_hospitals = [t for s, t, d in built.edges(data=True)
                      if s == "incident:1" and d["relation"] == "NEAR" and t.startswith("hospital:")]
    assert len(near_hospitals) == 2


def test_empty_graph():
    assert builder.build_graph_from_records().number_of_nodes() == 0


# -------------------------------------------------------------- graph rag

def test_seed_by_location_and_category(graph):
    seeds = graph_rag.find_seeds(graph, "Where can families get food in Kochi?")
    assert "location:kochi" in seeds
    assert "category:food" in seeds


def test_seed_by_entity_name_and_incident_number(graph):
    assert "hospital:2" in graph_rag.find_seeds(graph, "How many beds at Wayanad District Hospital?")
    assert "incident:2" in graph_rag.find_seeds(graph, "Status of incident #2")
    assert "incident:1" not in graph_rag.find_seeds(graph, "Status of incident #2")


def test_unrelated_question_has_no_seeds(graph):
    context = graph_rag.retrieve(graph, "What is the capital of France?")
    assert context.is_empty
    assert context.to_text() == ""


def test_multi_hop_retrieval_reaches_hospital_from_location(graph):
    # Kochi -> incident:1 -> hospital:1 is two hops.
    context = graph_rag.retrieve(graph, "What is happening in Kochi?", hops=2)
    ids = {node["id"] for node in context.nodes}
    assert {"incident:1", "hospital:1", "shelter:1"} <= ids
    assert "hospital:2" not in ids
    assert any("NEAR" in fact["text"] and "km" in fact["text"] for fact in context.facts)


def test_hops_zero_limits_to_seeds(graph):
    context = graph_rag.retrieve(graph, "What is happening in Kochi?", hops=0)
    assert {node["id"] for node in context.nodes} == {"location:kochi"}


def test_context_text_has_citable_references(graph):
    text = graph_rag.retrieve(graph, "Food in Kochi").to_text()
    assert "[N1]" in text and "[R1]" in text
    assert "Entities:" in text and "Relationships:" in text


def test_max_facts_cap(graph):
    context = graph_rag.retrieve(graph, "Food in Kochi", max_facts=2)
    assert len(context.facts) <= 2


def test_document_passage_included(graph):
    context = graph_rag.retrieve(graph, "food assistance")
    assert any(p["source"] == "Food assistance" for p in context.passages)


# ---------------------------------------------------------------- service

def test_query_without_llm_returns_no_answer(graph):
    with patch.object(service, "get_graph", return_value=graph):
        result = service.query(None, "Food in Kochi")
    assert result["answer"] is None and result["facts"]


def test_query_with_llm_uses_graph_facts_in_prompt(graph):
    llm = MagicMock()
    llm.invoke.return_value = SimpleNamespace(content="  Rice is available [N2].  ")
    with patch.object(service, "get_graph", return_value=graph):
        result = service.query(None, "Food in Kochi", llm=llm)
    assert result["answer"] == "Rice is available [N2]."
    assert "Rice Packs" in llm.invoke.call_args.args[0]


def test_query_with_llm_skips_call_when_nothing_matches(graph):
    llm = MagicMock()
    with patch.object(service, "get_graph", return_value=graph):
        result = service.query(None, "capital of France", llm=llm)
    llm.invoke.assert_not_called()
    assert "No entities" in result["answer"]


def test_context_for_goal_never_raises():
    with patch.object(service, "get_graph", side_effect=RuntimeError("boom")):
        assert service.context_for_goal(None, "Food in Kochi") == ""


def test_export_filters_and_limits(graph):
    result = service.export(graph, {"hospital"}, limit=10)
    assert {n["type"] for n in result["nodes"]} == {"hospital"}
    assert result["edges"] == []
    assert len(service.export(graph, None, limit=3)["nodes"]) == 3


def test_summary_counts(graph):
    summary = service.summarize(graph)
    assert summary["nodes_by_type"]["incident"] == 2
    assert summary["edges_by_relation"]["NEAR"] >= 2


# -------------------------------------------------------------------- api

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
    db.add_all([
        Incident(title="Flood in Kochi", description="Need food", location="Kochi", severity="HIGH",
                 affected_people=10, status="REPORTED", latitude=9.93, longitude=76.26),
        Hospital(hospital_name="Kochi General Hospital", total_beds=50, available_beds=10,
                 latitude=9.95, longitude=76.28),
        Shelter(shelter_name="Camp", location="Kochi", capacity=10, occupied_count=1),
        Resource(resource_name="Rice", category="Food", quantity=5, available_quantity=5, location="Kochi"),
    ])
    db.commit()
    hospital_id = db.query(Hospital).first().hospital_id
    for username, role, linked in [
        ("c", "Coordinator", None), ("s", "Stakeholder", None), ("h", "Hospital", hospital_id)
    ]:
        create_user(db, username, "Passw0rd!Test1", role, hospital_id=linked)
    db.close()

    service.clear_cache()
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
    service.clear_cache()


def auth(username, role):
    return {"Authorization": f"Bearer {create_access_token(username, role)}"}


def test_api_requires_authentication(client):
    assert client.get("/knowledge-graph").status_code in (401, 403)


def test_api_summary_and_export(client):
    summary = client.get("/knowledge-graph", headers=auth("s", "Stakeholder"))
    assert summary.status_code == 200
    assert summary.json()["nodes_by_type"]["incident"] == 1
    exported = client.get("/knowledge-graph/export?types=hospital", headers=auth("s", "Stakeholder"))
    assert [n["type"] for n in exported.json()["nodes"]] == ["hospital"]
    assert client.get("/knowledge-graph/export?types=bogus", headers=auth("s", "Stakeholder")).status_code == 400


def test_api_query_returns_facts(client):
    response = client.post("/knowledge-graph/query", json={"question": "Food in Kochi"},
                           headers=auth("c", "Coordinator"))
    assert response.status_code == 200
    body = response.json()
    assert body["facts"] and body["answer"] is None


def test_api_query_answer_requires_api_key(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    response = client.post("/knowledge-graph/query", json={"question": "Food in Kochi", "generate_answer": True},
                           headers=auth("c", "Coordinator"))
    assert response.status_code == 503


def test_api_node_lookup(client):
    ok = client.get("/knowledge-graph/node/incident:1", headers=auth("c", "Coordinator"))
    assert ok.status_code == 200 and ok.json()["neighbors"]
    assert client.get("/knowledge-graph/node/incident:99", headers=auth("c", "Coordinator")).status_code == 404


def test_api_rebuild_is_coordinator_only(client):
    assert client.post("/knowledge-graph/rebuild", headers=auth("s", "Stakeholder")).status_code == 403
    assert client.post("/knowledge-graph/rebuild", headers=auth("c", "Coordinator")).status_code == 200


def test_hospital_role_cannot_read_graph(client):
    assert client.get("/knowledge-graph", headers=auth("h", "Hospital")).status_code == 403


def test_endpoint_passes_graph_context_to_the_workflow(client):
    captured = {}

    def fake_run(goal, resources, media_evidence=None, graph_context=""):
        captured["graph"] = graph_context
        return {"goal": goal, "final_response": "ok"}

    with patch("src.api.main.get_rag_resources", return_value={}), \
         patch("src.workflows.supervisor_worker.run_supervisor_worker", side_effect=fake_run):
        response = client.post("/emergency/coordinate", headers=auth("c", "Coordinator"),
                               json={"goal": "Coordinate food for Kochi flood"})
    assert response.status_code == 200
    assert "Kochi" in captured["graph"]
    assert response.json()["graph_context"] == captured["graph"]


def test_analysis_prompt_includes_graph_facts():
    from src.workflows import supervisor_worker as sw

    llm = MagicMock()
    llm.invoke.return_value = SimpleNamespace(content="analysis")
    state = {"goal": "Food in Kochi", "research_results": [], "blocked_results": [],
             "graph_context": "Entities:\n[N1] Rice Packs"}
    with patch.object(sw, "get_llm", return_value=llm):
        sw.analysis_agent_node(state)
    assert "KNOWLEDGE GRAPH FACTS" in llm.invoke.call_args.args[0]
    assert "[N1] Rice Packs" in llm.invoke.call_args.args[0]
