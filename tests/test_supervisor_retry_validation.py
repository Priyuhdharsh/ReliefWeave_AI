
import pytest

import src.workflows.supervisor_worker as supervisor_worker


def make_worker_input():
    return {
        "task": {
            "task_id": "T001",
            "description": "Find food assistance for flood-affected families.",
            "priority": "high",
            "dependencies": [],
            "acceptance_criteria": [
                "Food assistance information is available."
            ],
        },
        "previous_results": [],
    }


def make_evidence(source, content):
    return {
        "source": source,
        "content": content,
        "score": 0.9,
    }


def configure_successful_executor(monkeypatch):
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        lambda **kwargs: {
            "status": "completed",
            "result": "Food assistance information found.",
            "evidence_status": "supported",
            "retrieved_documents": 1,
        },
    )

    monkeypatch.setattr(
        supervisor_worker,
        "evaluate_acceptance_status",
        lambda **kwargs: "satisfied",
    )


def test_database_transient_failure_then_recovery(monkeypatch):
    configure_successful_executor(monkeypatch)

    database_calls = {"count": 0}

    def fake_database_retrieval(task, top_k, session_factory):
        database_calls["count"] += 1

        if database_calls["count"] == 1:
            raise RuntimeError("Temporary database failure")

        return [
            make_evidence(
                "database:incident:1",
                "Chennai flood incident is active.",
            )
        ]

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_database_evidence",
        fake_database_retrieval,
    )

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        lambda task, top_k: [
            make_evidence(
                "food_guide.txt",
                "Food assistance registration is available.",
            )
        ],
    )

    agent = supervisor_worker.make_research_agent(
        resources={},
        session_factory=lambda: object(),
    )

    output = agent(make_worker_input())
    result = output["research_results"][0]

    assert database_calls["count"] == 2
    assert result["status"] == "completed"
    assert result["attempts"] == 2
    assert result["database_evidence_count"] == 1
    assert result["mcp_evidence_count"] == 1


def test_database_failure_after_all_attempts_returns_fallback(monkeypatch):
    database_calls = {"count": 0}
    mcp_calls = {"count": 0}
    executor_calls = {"count": 0}

    def fake_database_retrieval(task, top_k, session_factory):
        database_calls["count"] += 1
        raise RuntimeError("Database unavailable")

    def fake_mcp_retrieval(task, top_k):
        mcp_calls["count"] += 1
        return []

    def fake_execute_task(**kwargs):
        executor_calls["count"] += 1
        return {}

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_database_evidence",
        fake_database_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        fake_mcp_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        fake_execute_task,
    )

    agent = supervisor_worker.make_research_agent(
        resources={},
        session_factory=lambda: object(),
    )

    output = agent(make_worker_input())
    result = output["research_results"][0]

    assert database_calls["count"] == 3
    assert mcp_calls["count"] == 0
    assert executor_calls["count"] == 0

    assert result["status"] == "failed"
    assert result["evidence_status"] == "not_found"
    assert result["acceptance_status"] == "not_assessed"
    assert result["attempts"] == 3
    assert "failed after 3 attempts" in result["result"]


def test_mcp_transient_failure_then_recovery(monkeypatch):
    configure_successful_executor(monkeypatch)

    database_calls = {"count": 0}
    mcp_calls = {"count": 0}

    def fake_database_retrieval(task, top_k, session_factory):
        database_calls["count"] += 1
        return [
            make_evidence(
                "database:incident:1",
                "Chennai flood incident is active.",
            )
        ]

    def fake_mcp_retrieval(task, top_k):
        mcp_calls["count"] += 1

        if mcp_calls["count"] == 1:
            raise RuntimeError("Temporary MCP failure")

        return [
            make_evidence(
                "food_guide.txt",
                "Food assistance registration is available.",
            )
        ]

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_database_evidence",
        fake_database_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        fake_mcp_retrieval,
    )

    agent = supervisor_worker.make_research_agent(
        resources={},
        session_factory=lambda: object(),
    )

    output = agent(make_worker_input())
    result = output["research_results"][0]

    assert database_calls["count"] == 2
    assert mcp_calls["count"] == 2

    assert result["status"] == "completed"
    assert result["attempts"] == 2
    assert result["database_evidence_count"] == 1
    assert result["mcp_evidence_count"] == 1


def test_database_and_mcp_failures_eventually_return_safe_fallback(
    monkeypatch,
):
    database_calls = {"count": 0}
    mcp_calls = {"count": 0}
    executor_calls = {"count": 0}

    def fake_database_retrieval(task, top_k, session_factory):
        database_calls["count"] += 1

        if database_calls["count"] == 1:
            raise RuntimeError("Database connection lost")

        return [
            make_evidence(
                "database:incident:1",
                "Chennai flood incident is active.",
            )
        ]

    def fake_mcp_retrieval(task, top_k):
        mcp_calls["count"] += 1
        raise RuntimeError("MCP knowledge service unavailable")

    def fake_execute_task(**kwargs):
        executor_calls["count"] += 1
        return {}

    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_database_evidence",
        fake_database_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "retrieve_mcp_evidence",
        fake_mcp_retrieval,
    )
    monkeypatch.setattr(
        supervisor_worker,
        "execute_task",
        fake_execute_task,
    )

    agent = supervisor_worker.make_research_agent(
        resources={},
        session_factory=lambda: object(),
    )

    output = agent(make_worker_input())
    result = output["research_results"][0]

    # Attempt 1: DB fails, so MCP is not called.
    # Attempts 2 and 3: DB succeeds, but MCP fails.
    assert database_calls["count"] == 3
    assert mcp_calls["count"] == 2
    assert executor_calls["count"] == 0

    assert result["status"] == "failed"
    assert result["evidence_status"] == "not_found"
    assert result["acceptance_status"] == "not_assessed"
    assert result["attempts"] == 3
    assert "failed after 3 attempts" in result["result"]
