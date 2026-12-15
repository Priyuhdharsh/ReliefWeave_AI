"""
Day 20 - MCP + LangGraph integration tests.

Run from the ReliefWeave_AI project root:

    pytest tests/test_mcp_langgraph_integration.py -v

These tests mock the MCP boundary and the task executor. They verify that:
1. MCP evidence is passed into the Research Agent's task executor.
2. Empty MCP results are passed as an empty list (no silent fallback).
3. A transient MCP failure is retried and can recover.
4. Repeated MCP failures produce a safe failed-task result.
5. LangGraph still creates separate Research Agent sends for parallel tasks.
"""

import pytest
from langgraph.types import Send

import src.workflows.supervisor_worker as supervisor_worker


def _make_task(
    task_id="T001",
    description="Identify families requiring food assistance.",
    dependencies=None,
    acceptance_criteria=None,
):
    return {
        "task_id": task_id,
        "description": description,
        "priority": "high",
        "dependencies": dependencies or [],
        "acceptance_criteria": acceptance_criteria
        if acceptance_criteria is not None
        else ["A verified list of affected families is available."],
    }


def _make_worker_input(task=None, previous_results=None):
    return {
        "task": task or _make_task(),
        "previous_results": previous_results or [],
    }


def test_research_agent_passes_mcp_evidence_to_execute_task(monkeypatch):
    """Research Agent must hand MCP evidence to execute_task unchanged."""

    mcp_evidence = [
        {
            "content": "Food assistance registration is available at the relief center.",
            "source": "food_assistance_guide.txt",
            "score": 0.91,
        }
    ]
    captured = {}

    def fake_retrieve_mcp_evidence(task, top_k=5):
        assert task == "Identify families requiring food assistance."
        assert top_k == 5
        return mcp_evidence

    def fake_execute_task(**kwargs):
        captured.update(kwargs)
        return {
            "status": "completed",
            "result": "The retrieved guide describes the registration process.",
            "evidence_status": "supported",
            "retrieved_documents": 1,
        }

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        fake_retrieve_mcp_evidence,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        fake_execute_task,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "evaluate_acceptance_status",
        lambda **kwargs: "partially_satisfied",
    )

    previous_results = ["Previous task: disaster location identified."]
    agent = supervisor_worker.make_research_agent(resources={"test": True})

    output = agent(
        _make_worker_input(previous_results=previous_results)
    )

    assert captured["external_evidence"] == mcp_evidence
    assert captured["resources"] == {"test": True}
    assert captured["previous_results"] == previous_results
    assert captured["acceptance_criteria"] == [
        "A verified list of affected families is available."
    ]

    result = output["research_results"][0]
    assert result["task_id"] == "T001"
    assert result["status"] == "completed"
    assert result["evidence_status"] == "supported"
    assert result["attempts"] == 1


def test_empty_mcp_evidence_is_passed_without_fallback(monkeypatch):
    """
    An empty MCP result must reach execute_task as [].

    The executor is responsible for returning not_found; the Research Agent
    must not replace the empty list with another retrieval source.
    """

    captured = {}

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        lambda task, top_k=5: [],
    )

    def fake_execute_task(**kwargs):
        captured.update(kwargs)
        return {
            "status": "completed",
            "result": "No supporting evidence was found.",
            "evidence_status": "not_found",
            "retrieved_documents": 0,
        }

    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        fake_execute_task,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "evaluate_acceptance_status",
        lambda **kwargs: "not_assessed",
    )

    agent = supervisor_worker.make_research_agent(resources={})
    output = agent(_make_worker_input())

    assert "external_evidence" in captured
    assert captured["external_evidence"] == []

    result = output["research_results"][0]
    assert result["evidence_status"] == "not_found"
    assert result["acceptance_status"] == "not_assessed"


def test_research_agent_retries_after_transient_mcp_failure(monkeypatch):
    """A temporary MCP failure should be retried before task execution."""

    calls = {"retrieve": 0, "execute": 0}

    def fake_retrieve_mcp_evidence(task, top_k=5):
        calls["retrieve"] += 1
        if calls["retrieve"] == 1:
            raise RuntimeError("Temporary MCP connection failure.")
        return [
            {
                "content": "A verified relief center is listed.",
                "source": "relief_centers.txt",
                "score": 0.88,
            }
        ]

    def fake_execute_task(**kwargs):
        calls["execute"] += 1
        assert kwargs["external_evidence"]
        return {
            "status": "completed",
            "result": "A relief center is listed in the retrieved evidence.",
            "evidence_status": "supported",
            "retrieved_documents": 1,
        }

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        fake_retrieve_mcp_evidence,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        fake_execute_task,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "evaluate_acceptance_status",
        lambda **kwargs: "partially_satisfied",
    )

    agent = supervisor_worker.make_research_agent(resources={})
    output = agent(_make_worker_input())

    result = output["research_results"][0]
    assert calls["retrieve"] == 2
    assert calls["execute"] == 1
    assert result["status"] == "completed"
    assert result["attempts"] == 2


def test_research_agent_returns_safe_failure_after_mcp_retries(monkeypatch):
    """After all allowed attempts, the Research Agent must return a failure."""

    calls = {"retrieve": 0, "execute": 0}

    def failing_retrieval(task, top_k=5):
        calls["retrieve"] += 1
        raise RuntimeError("MCP server is unavailable.")

    def should_not_execute(**kwargs):
        calls["execute"] += 1
        raise AssertionError("Task executor must not run without MCP evidence.")

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        failing_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        should_not_execute,
    )

    agent = supervisor_worker.make_research_agent(resources={})
    output = agent(_make_worker_input())

    result = output["research_results"][0]
    expected_attempts = supervisor_worker.MAX_WORKER_RETRIES + 1

    assert calls["retrieve"] == expected_attempts
    assert calls["execute"] == 0
    assert result["status"] == "failed"
    assert result["evidence_status"] == "not_found"
    assert result["acceptance_status"] == "not_assessed"
    assert result["attempts"] == expected_attempts
    assert "MCP server is unavailable" in result["result"]


def test_route_to_research_agents_fans_out_ready_tasks_in_parallel():
    """Independent ready tasks should each become a Research Agent Send."""

    task_one = _make_task(task_id="T001")
    task_two = _make_task(
        task_id="T002",
        description="Identify families requiring medical support.",
    )

    state = {
        "ready_tasks": [task_one, task_two],
        "research_results": [],
        "blocked_results": [],
    }

    sends = supervisor_worker.route_to_research_agents(state)

    assert len(sends) == 2
    assert all(isinstance(item, Send) for item in sends)
    assert all(item.node == "research_agent" for item in sends)
    assert [item.arg["task"]["task_id"] for item in sends] == [
        "T001",
        "T002",
    ]


def test_route_to_research_agents_preserves_dependency_context():
    """A dependent task should receive its prerequisite result as context."""

    dependent_task = _make_task(
        task_id="T002",
        description="Allocate food assistance to identified families.",
        dependencies=["T001"],
    )

    prerequisite_result = {
        "task_id": "T001",
        "task": "Identify families requiring food assistance.",
        "status": "completed",
        "evidence_status": "supported",
        "result": "Three families were identified in the supplied records.",
    }

    state = {
        "ready_tasks": [dependent_task],
        "research_results": [prerequisite_result],
        "blocked_results": [],
    }

    sends = supervisor_worker.route_to_research_agents(state)

    assert len(sends) == 1
    assert sends[0].node == "research_agent"
    assert sends[0].arg["previous_results"] == [
        (
            "Task: Identify families requiring food assistance.\n"
            "Result: Three families were identified in the supplied records."
        )
    ]


def test_route_to_research_agents_advances_when_no_tasks_are_ready():
    """If the batch has no ready tasks, routing should advance the supervisor."""

    state = {
        "ready_tasks": [],
        "research_results": [],
        "blocked_results": [],
    }

    route = supervisor_worker.route_to_research_agents(state)

    assert route == "supervisor_advance"
