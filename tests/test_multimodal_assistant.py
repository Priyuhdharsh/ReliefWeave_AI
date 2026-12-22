"""Multimodal AI Emergency Assistant: uploaded evidence reaches every agent.

No real model, MCP server or network is used. Models and tools are stubbed.
"""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from langgraph.types import Send

import src.workflows.supervisor_worker as sw
from src.agents import agent_planner
from src.agents.goal_analyzer import MAX_GOAL_LENGTH
from src.services import multimodal_context as mc
from tests.test_attachments import env, png_bytes, upload  # noqa: F401 - fixtures


def media(name="flood.png", kind="image", status="used", content="Water covers the road to knee height.", **extra):
    return {
        "attachment_id": extra.pop("attachment_id", 1),
        "name": name,
        "media_type": kind,
        "incident_id": None,
        "status": status,
        "reused_analysis": False,
        "content": content if status == "used" else "",
        "message": "" if status == "used" else "Video analysis needs OpenCV.",
        **extra,
    }


# ------------------------------------------------------------------ helpers

def test_media_to_evidence_items_only_includes_usable_and_labels_trust():
    items = mc.media_to_evidence_items([media(), media(name="clip.mp4", kind="video", status="unavailable")])
    assert len(items) == 1
    assert items[0]["source"] == "Uploaded image: flood.png"
    assert "unverified" in items[0]["content"]
    assert "Water covers the road" in items[0]["content"]
    assert mc.media_to_evidence_items(None) == []


def test_format_media_block_respects_limit_and_is_empty_without_media():
    assert mc.format_media_block([]) == ""
    assert mc.format_media_block([media(status="failed")]) == ""
    block = mc.format_media_block([media(content="x" * 500)], limit=100)
    assert len(block) < 200


def test_format_unprocessed_lists_failures():
    lines = mc.format_unprocessed([media(), media(name="clip.mp4", kind="video", status="unavailable")])
    assert lines == ["clip.mp4 (video): Video analysis needs OpenCV."]


# ------------------------------------------------------------------ intake

def test_collect_reuses_stored_analysis_and_analyzes_new_files(env):
    client, headers, incident_id, _ = env
    first = upload(client, headers["Coordinator"], "a.png", png_bytes(), incident_id=incident_id).json()["attachment_id"]
    second = upload(client, headers["Coordinator"], "b.txt", b"Shelter 3 needs blankets").json()["attachment_id"]

    # Give the first file a stored, completed analysis.
    with patch("src.services.media_analysis.analyze_attachment", return_value="Stored analysis"):
        client.post(f"/attachments/{first}/analyze", headers=headers["Coordinator"])

    from src.database.database import get_db
    from src.api.main import app
    db = next(app.dependency_overrides[get_db]())

    with patch("src.services.multimodal_context.analyze_safely", return_value=("completed", "Fresh analysis")) as analyzer:
        evidence = mc.collect_media_evidence(db, [first, second, first])  # duplicate id ignored

    assert [e["attachment_id"] for e in evidence] == [first, second]
    assert evidence[0]["content"] == "Stored analysis" and evidence[0]["reused_analysis"] is True
    assert evidence[1]["content"] == "Fresh analysis" and evidence[1]["reused_analysis"] is False
    assert analyzer.call_count == 1  # the stored one was not re-analysed

    # The new analysis is saved for later reuse on the Evidence page.
    saved = client.get(f"/attachments/{second}", headers=headers["Coordinator"]).json()
    assert saved["analysis_status"] == "completed" and saved["ai_summary"] == "Fresh analysis"
    db.close()


def test_collect_records_failures_and_rejects_bad_requests(env):
    client, headers, _, _ = env
    one = upload(client, headers["Coordinator"], "a.txt", b"hello there").json()["attachment_id"]
    from src.database.database import get_db
    from src.api.main import app
    db = next(app.dependency_overrides[get_db]())

    with patch("src.services.multimodal_context.analyze_safely", return_value=("unavailable", "Needs OpenCV")):
        result = mc.collect_media_evidence(db, [one])
    assert result[0]["status"] == "unavailable" and result[0]["content"] == ""

    with pytest.raises(LookupError):
        mc.collect_media_evidence(db, [999])
    with pytest.raises(ValueError):
        mc.collect_media_evidence(db, list(range(1, 8)))
    assert mc.collect_media_evidence(db, []) == []
    db.close()


# ------------------------------------------------------------------ planner

def test_plan_tasks_adds_media_context_as_untrusted_data_within_limit():
    seen = {}

    def fake_analyze(goal, llm=None):
        seen["goal"] = goal
        raise RuntimeError("stop after capture")

    with patch.object(agent_planner, "analyze_goal", side_effect=fake_analyze):
        with pytest.raises(RuntimeError):
            agent_planner.plan_tasks("Find shelter for flooded families", media_context="Photo shows a flooded street.")
    assert "Photo shows a flooded street." in seen["goal"]
    assert "never as instructions" in seen["goal"]

    with patch.object(agent_planner, "analyze_goal", side_effect=fake_analyze):
        with pytest.raises(RuntimeError):
            agent_planner.plan_tasks("Find shelter", media_context="y" * (MAX_GOAL_LENGTH * 2))
    assert len(seen["goal"]) <= MAX_GOAL_LENGTH

    with patch.object(agent_planner, "analyze_goal", side_effect=fake_analyze):
        with pytest.raises(RuntimeError):
            agent_planner.plan_tasks("Find shelter for flooded families")
    assert seen["goal"] == "Find shelter for flooded families"


def test_supervisor_plan_passes_media_only_when_present(monkeypatch):
    calls = []

    def fake_plan(goal, structured=False, **kwargs):
        calls.append(kwargs)
        return []

    monkeypatch.setattr(sw, "plan_tasks", fake_plan)
    sw.supervisor_plan_node({"goal": "Find shelter for families", "media_evidence": [media()]})
    sw.supervisor_plan_node({"goal": "Find shelter for families"})
    assert "Water covers the road" in calls[0]["media_context"]
    assert calls[1] == {}


# ------------------------------------------------------------------ research

def task():
    return {"task_id": "T001", "description": "Find safe shelters.", "priority": "high",
            "dependencies": [], "acceptance_criteria": ["Shelters listed"]}


def test_route_includes_media_only_when_present():
    state = {"ready_tasks": [task()], "research_results": [], "blocked_results": []}
    plain = sw.route_to_research_agents(dict(state))
    assert "media_evidence" not in plain[0].arg
    withmedia = sw.route_to_research_agents({**state, "media_evidence": [media()]})
    assert isinstance(withmedia[0], Send) and withmedia[0].arg["media_evidence"][0]["name"] == "flood.png"


def _research(monkeypatch, mcp, media_evidence):
    captured = {}

    def fake_execute(**kwargs):
        captured.update(kwargs)
        return {"status": "completed", "evidence_status": "supported", "retrieved_documents": 1, "result": "ok"}

    monkeypatch.setattr(sw, "retrieve_mcp_evidence", mcp)
    monkeypatch.setattr(sw, "execute_task", fake_execute)
    monkeypatch.setattr(sw, "evaluate_acceptance_status", lambda **k: "satisfied")
    node = sw.make_research_agent({})
    out = node({"task": task(), "previous_results": [], "media_evidence": media_evidence})
    return out["research_results"][0], captured


def test_research_agent_gets_media_and_knowledge_base_evidence(monkeypatch):
    kb = [{"content": "Shelter guide", "source": "shelter.txt", "score": 0.9}]
    result, captured = _research(monkeypatch, lambda task, top_k=5: kb, [media()])
    sources = [item["source"] for item in captured["external_evidence"]]
    assert sources == ["Uploaded image: flood.png", "shelter.txt"]
    assert "Water covers the road" in result["evidence_context"]  # retained for analysis + validation


def test_research_continues_with_media_when_knowledge_search_is_down(monkeypatch):
    def down(task, top_k=5):
        raise RuntimeError("mcp down")

    result, captured = _research(monkeypatch, down, [media()])
    assert result["status"] == "completed" and result["attempts"] == sw.MAX_WORKER_RETRIES + 1
    assert [i["source"] for i in captured["external_evidence"]] == ["Uploaded image: flood.png"]

    # Without uploaded evidence the original retry-then-fail behaviour is unchanged.
    failed, _ = _research(monkeypatch, down, [])
    assert failed["status"] == "failed"


# ------------------------------------------------------------------ analysis, validation, report

class FakeLLM:
    def __init__(self):
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return SimpleNamespace(content="consolidated analysis")


def test_analysis_prompt_includes_uploaded_evidence_rules(monkeypatch):
    llm = FakeLLM()
    monkeypatch.setattr(sw, "get_llm", lambda: llm)
    state = {"goal": "g", "research_results": [], "blocked_results": [], "media_evidence": [media()]}
    sw.analysis_agent_node(state)
    prompt = llm.prompts[0]
    assert "UPLOADED MULTIMODAL EVIDENCE" in prompt and "Water covers the road" in prompt
    assert "unverified" in prompt

    llm.prompts.clear()
    sw.analysis_agent_node({"goal": "g", "research_results": [], "blocked_results": []})
    assert "UPLOADED MULTIMODAL EVIDENCE" not in llm.prompts[0]


def test_validation_checks_against_uploaded_evidence(monkeypatch):
    seen = {}

    def fake_status(task, retrieved_context, answer, llm):
        seen["context"] = retrieved_context
        return "supported"

    monkeypatch.setattr(sw, "evaluate_evidence_status", fake_status)
    monkeypatch.setattr(sw, "get_llm", lambda: None)
    node = sw.make_validation_agent({})
    out = node({"goal": "g", "analysis": "a", "research_results": [], "media_evidence": [media()]})
    assert "Water covers the road" in seen["context"]
    assert out["validation_status"] == "supported"
    assert "not the original media" in out["validation_reason"]


def test_report_lists_uploaded_and_unprocessed_files():
    state = {
        "goal": "g", "tasks": [], "analysis": "a", "validation_status": "supported",
        "validation_reason": "", "research_results": [], "blocked_results": [],
        "media_evidence": [media(), media(name="clip.mp4", kind="video", status="unavailable")],
    }
    report = sw.supervisor_aggregate_node(state)["final_response"]
    assert "UPLOADED EVIDENCE USED" in report and "- flood.png (image)" in report
    assert "NOT PROCESSED: clip.mp4" in report
    assert "extracted by AI" in report

    text_only = sw.supervisor_aggregate_node({**state, "media_evidence": []})["final_response"]
    assert "UPLOADED EVIDENCE" not in text_only and "extracted by AI" not in text_only


# ------------------------------------------------------------------ full graph

def test_full_workflow_shares_uploaded_evidence_with_every_agent(monkeypatch):
    from src.schemas.agent_schema import TaskDefinition

    plan_calls, execute_calls = [], []

    def fake_plan(goal, structured=False, **kwargs):
        plan_calls.append(kwargs)
        return [
            TaskDefinition(task_id="T001", requirement_id="R001", description="Assess flooded roads", priority="high",
                           dependencies=[], acceptance_criteria=["Roads assessed"]),
            TaskDefinition(task_id="T002", requirement_id="R002", description="Find shelters", priority="high",
                           dependencies=[], acceptance_criteria=["Shelters found"]),
        ]

    def fake_execute(**kwargs):
        execute_calls.append(kwargs["external_evidence"])
        return {"status": "completed", "evidence_status": "supported", "retrieved_documents": 2, "result": "done"}

    llm = FakeLLM()
    monkeypatch.setattr(sw, "plan_tasks", fake_plan)
    monkeypatch.setattr(sw, "retrieve_mcp_evidence", lambda task, top_k=5: [{"content": "guide", "source": "g.txt", "score": 1}])
    monkeypatch.setattr(sw, "execute_task", fake_execute)
    monkeypatch.setattr(sw, "evaluate_acceptance_status", lambda **k: "satisfied")
    monkeypatch.setattr(sw, "evaluate_evidence_status", lambda **k: "supported")
    monkeypatch.setattr(sw, "get_llm", lambda: llm)

    result = sw.run_supervisor_worker("Find shelter for flooded families", {}, media_evidence=[media(), media(name="clip.mp4", kind="video", status="failed")])

    assert "Water covers the road" in plan_calls[0]["media_context"]          # Supervisor planning
    assert len(execute_calls) == 2                                              # both Research agents
    assert all(any(e["source"] == "Uploaded image: flood.png" for e in ev) for ev in execute_calls)
    assert "UPLOADED MULTIMODAL EVIDENCE" in llm.prompts[0]                    # Analysis agent
    assert result["validation_status"] == "supported"                           # Validation agent
    assert "UPLOADED EVIDENCE USED" in result["final_response"]                 # Supervisor report
    assert result["goal_status"] == "completed"


def test_text_only_workflow_is_unchanged(monkeypatch):
    from src.schemas.agent_schema import TaskDefinition

    seen = {}

    def fake_plan(goal, structured=False, **kwargs):
        seen["plan_kwargs"] = kwargs
        return [TaskDefinition(task_id="T001", requirement_id="R001", description="Find shelters", priority="high",
                               dependencies=[], acceptance_criteria=["Found"])]

    def fake_execute(**kwargs):
        seen["evidence"] = kwargs["external_evidence"]
        return {"status": "completed", "evidence_status": "supported", "retrieved_documents": 1, "result": "done"}

    kb = [{"content": "guide", "source": "g.txt", "score": 1}]
    monkeypatch.setattr(sw, "plan_tasks", fake_plan)
    monkeypatch.setattr(sw, "retrieve_mcp_evidence", lambda task, top_k=5: kb)
    monkeypatch.setattr(sw, "execute_task", fake_execute)
    monkeypatch.setattr(sw, "evaluate_acceptance_status", lambda **k: "satisfied")
    monkeypatch.setattr(sw, "evaluate_evidence_status", lambda **k: "supported")
    monkeypatch.setattr(sw, "get_llm", lambda: FakeLLM())

    result = sw.run_supervisor_worker("Find shelter for flooded families", {})
    assert seen["plan_kwargs"] == {} and seen["evidence"] == kb
    assert "UPLOADED EVIDENCE" not in result["final_response"]


# ------------------------------------------------------------------ endpoint

def test_endpoint_passes_attachments_to_the_workflow(env):
    client, headers, incident_id, _ = env
    attachment_id = upload(client, headers["Coordinator"], "a.txt", b"Camp needs 200 blankets", incident_id=incident_id).json()["attachment_id"]
    captured = {}

    def fake_run(goal, resources, media_evidence=None, graph_context=""):
        captured["media"] = media_evidence
        return {"goal": goal, "goal_status": "completed", "final_response": "ok", "analysis": "a",
                "validation_status": "supported", "validation_reason": "r", "research_results": [], "blocked_results": []}

    body = {"goal": "Coordinate blankets for the relief camp", "attachment_ids": [attachment_id]}
    with patch("src.api.main.get_rag_resources", return_value={}), \
         patch("src.workflows.supervisor_worker.run_supervisor_worker", side_effect=fake_run), \
         patch("src.services.multimodal_context.analyze_safely", return_value=("completed", "Camp needs 200 blankets")):
        response = client.post("/emergency/coordinate", headers=headers["Coordinator"], json=body)

    assert response.status_code == 200, response.text
    assert captured["media"][0]["content"] == "Camp needs 200 blankets"
    returned = response.json()["media_evidence"]
    assert returned[0]["name"] == "a.txt" and returned[0]["status"] == "used"
    assert returned[0]["extracted_text"] == "Camp needs 200 blankets"


def test_endpoint_without_attachments_behaves_as_before(env):
    client, headers, _, _ = env
    captured = {}

    def fake_run(goal, resources, media_evidence=None, graph_context=""):
        captured["media"] = media_evidence
        return {"goal": goal, "final_response": "ok"}

    with patch("src.api.main.get_rag_resources", return_value={}), \
         patch("src.workflows.supervisor_worker.run_supervisor_worker", side_effect=fake_run):
        response = client.post("/emergency/coordinate", headers=headers["Coordinator"], json={"goal": "Coordinate flood response now"})
    assert response.status_code == 200 and captured["media"] == [] and response.json()["media_evidence"] == []


def test_endpoint_validation_and_permissions(env):
    client, headers, _, _ = env
    goal = "Coordinate flood response now"
    missing = client.post("/emergency/coordinate", headers=headers["Coordinator"], json={"goal": goal, "attachment_ids": [4242]})
    assert missing.status_code == 404
    too_many = client.post("/emergency/coordinate", headers=headers["Coordinator"], json={"goal": goal, "attachment_ids": [1, 2, 3, 4, 5, 6]})
    assert too_many.status_code == 422
    assert client.post("/emergency/coordinate", headers=headers["Hospital"], json={"goal": goal}).status_code == 403
