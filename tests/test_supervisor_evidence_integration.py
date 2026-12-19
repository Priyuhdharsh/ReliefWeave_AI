
import pytest

import src.workflows.supervisor_worker as supervisor_worker


def make_worker_input():
    return {
        "task": {
            "task_id": "T001",
            "description": "Identify families requiring food assistance in Chennai.",
            "priority": "high",
            "dependencies": [],
            "acceptance_criteria": [
                "Relevant food assistance evidence is available."
            ],
        },
        "previous_results": [
            "Previous task: Chennai flood-affected areas identified."
        ],
    }


def test_database_session_is_closed_after_success(monkeypatch):
    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    session = FakeSession()
    captured = {}

    def fake_collect_operational_evidence(db, query, top_k):
        captured["db"] = db
        captured["query"] = query
        captured["top_k"] = top_k
        return [{"content": "Chennai incident", "source": "database:incident:1", "score": 0.8}]

    monkeypatch.setattr(
        supervisor_worker,
        "collect_operational_evidence",
        fake_collect_operational_evidence,
    )

    result = supervisor_worker.retrieve_database_evidence(
        task="Chennai flood",
        top_k=10,
        session_factory=lambda: session,
    )

    assert result[0]["source"] == "database:incident:1"
    assert captured["db"] is session
    assert captured["query"] == "Chennai flood"
    assert captured["top_k"] == 10
    assert session.closed is True


def test_database_session_is_closed_when_retrieval_fails(monkeypatch):
    class FakeSession:
        closed = False

        def close(self):
            self.closed = True

    session = FakeSession()

    def fake_collect_operational_evidence(**kwargs):
        raise RuntimeError("Database retrieval failed")

    monkeypatch.setattr(
        supervisor_worker,
        "collect_operational_evidence",
        fake_collect_operational_evidence,
    )

    with pytest.raises(RuntimeError, match="Database retrieval failed"):
        supervisor_worker.retrieve_database_evidence(
            task="Chennai flood",
            session_factory=lambda: session,
        )

    assert session.closed is True


def test_combine_evidence_removes_duplicates_and_preserves_sources():
    database_evidence = [
        {
            "content": "Chennai flood incident is active.",
            "source": "database:incident:1",
            "score": 0.9,
        },
        {
            "content": "Hospital has 40 available beds.",
            "source": "database:hospital:2",
            "score": 0.8,
        },
    ]

    mcp_evidence = [
        {
            "content": "Chennai flood incident is active.",
            "source": "database:incident:1",
            "score": 0.9,
        },
        {
            "content": "Food assistance registration is available.",
            "source": "food_assistance_guide.txt",
            "score": 0.95,
        },
    ]

    combined = supervisor_worker.combine_evidence(
        database_evidence=database_evidence,
        mcp_evidence=mcp_evidence,
    )

    assert len(combined) == 3

    sources = {item["source"] for item in combined}

    assert sources == {
        "database:incident:1",
        "database:hospital:2",
        "food_assistance_guide.txt",
    }


def test_combine_evidence_ignores_invalid_content():
    database_evidence = [
        {
            "content": "",
            "source": "database:incident:1",
            "score": 0.5,
        },
        {
            "content": None,
            "source": "database:incident:2",
            "score": 0.4,
        },
    ]

    mcp_evidence = [
        {
            "content": "   ",
            "source": "empty.txt",
            "score": 0.3,
        },
    ]

    combined = supervisor_worker.combine_evidence(
        database_evidence=database_evidence,
        mcp_evidence=mcp_evidence,
    )

    assert combined == []


def test_research_agent_combines_database_and_mcp_evidence(monkeypatch):
    database_evidence = [
        {
            "content": "Chennai flood incident is active.",
            "source": "database:incident:1",
            "score": 0.9,
        },
    ]

    mcp_evidence = [
        {
            "content": "Food assistance registration is available.",
            "source": "food_assistance_guide.txt",
            "score": 0.95,
        },
    ]

    captured = {}

    def fake_database_retrieval(task, top_k, session_factory):
        captured["database_task"] = task
        captured["session_factory"] = session_factory
        return database_evidence

    def fake_mcp_retrieval(task, top_k):
        captured["mcp_task"] = task
        captured["mcp_top_k"] = top_k
        return mcp_evidence

    def fake_execute_task(**kwargs):
        captured["execute_kwargs"] = kwargs

        return {
            "status": "completed",
            "result": "Food assistance information was found.",
            "evidence_status": "supported",
            "retrieved_documents": 2,
        }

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

    monkeypatch.setattr(
        supervisor_worker,
        "evaluate_acceptance_status",
        lambda **kwargs: "partially_satisfied",
    )

    fake_session_factory = lambda: object()

    agent = supervisor_worker.make_research_agent(
        resources={"test_resource": True},
        session_factory=fake_session_factory,
    )

    output = agent(make_worker_input())

    result = output["research_results"][0]
    execute_kwargs = captured["execute_kwargs"]

    combined_evidence = execute_kwargs["external_evidence"]

    assert len(combined_evidence) == 2

    assert {
        item["source"] for item in combined_evidence
    } == {
        "database:incident:1",
        "food_assistance_guide.txt",
    }

    assert captured["database_task"] == (
        "Identify families requiring food assistance in Chennai."
    )

    assert captured["mcp_task"] == captured["database_task"]
    assert captured["mcp_top_k"] == 5
    assert captured["session_factory"] is fake_session_factory

    assert execute_kwargs["resources"] == {"test_resource": True}

    assert execute_kwargs["previous_results"] == [
        "Previous task: Chennai flood-affected areas identified."
    ]

    assert result["status"] == "completed"
    assert result["evidence_status"] == "supported"
    assert result["database_evidence_count"] == 1
    assert result["mcp_evidence_count"] == 1

    assert "database:incident:1" in result["evidence_context"]
    assert "food_assistance_guide.txt" in result["evidence_context"]
    assert "Food assistance registration is available." in (
        result["evidence_context"]
    )
