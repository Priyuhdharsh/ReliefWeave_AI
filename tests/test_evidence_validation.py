from types import SimpleNamespace

import pytest

from src.agents.agent_executor import evaluate_evidence_status
from src.workflows.supervisor_worker import make_validation_agent


class FakeLLM:
    def __init__(self, content):
        self.content = content
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return SimpleNamespace(content=self.content)


def test_evaluator_accepts_supported_status():
    llm = FakeLLM("supported")
    status = evaluate_evidence_status(
        task="Describe the shelter process",
        retrieved_context="The document describes shelter registration.",
        answer="The document describes shelter registration.",
        llm=llm,
    )
    assert status == "supported"


def test_evaluator_prompt_distinguishes_process_from_action():
    llm = FakeLLM("partially_supported")
    status = evaluate_evidence_status(
        task="Was food delivered?",
        retrieved_context="The document describes a food distribution procedure.",
        answer="Food was delivered to affected families.",
        llm=llm,
    )
    assert status == "partially_supported"
    assert "does NOT prove food was distributed" in llm.prompts[0]


def test_empty_context_returns_not_found_without_calling_llm():
    status = evaluate_evidence_status(
        task="Was medical support delivered?",
        retrieved_context="",
        answer="Medical support was delivered.",
        llm=FakeLLM("supported"),
    )
    assert status == "not_found"


def test_invalid_evaluator_status_raises_value_error():
    with pytest.raises(ValueError, match="Invalid evidence status"):
        evaluate_evidence_status(
            task="Check evidence",
            retrieved_context="Relevant evidence",
            answer="Claim",
            llm=FakeLLM("mostly supported"),
        )


def test_validation_uses_research_mcp_evidence(monkeypatch):
    captured = {}

    def fake_evaluate(**kwargs):
        captured.update(kwargs)
        return "partially_supported"

    monkeypatch.setattr(
        "src.workflows.supervisor_worker.evaluate_evidence_status",
        fake_evaluate,
    )
    monkeypatch.setattr(
        "src.workflows.supervisor_worker.get_llm",
        lambda: FakeLLM("supported"),
    )

    validator = make_validation_agent(resources={"unused": True})
    result = validator({
        "goal": "Arrange food assistance",
        "analysis": "Food distribution procedures are documented.",
        "research_results": [{
            "task_id": "T001",
            "task": "Find food assistance procedures",
            "evidence_context": (
                "Source: food_guide.txt\n"
                "Content: The document describes distribution procedures."
            ),
        }],
    })

    assert result["validation_status"] == "partially_supported"
    assert "food_guide.txt" in captured["retrieved_context"]
    assert captured["answer"] == "Food distribution procedures are documented."


def test_validation_does_not_run_internal_retrieval_without_mcp_evidence(
    monkeypatch,
):
    def unexpected_retrieval(*args, **kwargs):
        raise AssertionError("Validation must not perform internal retrieval.")

    monkeypatch.setattr(
        "src.workflows.supervisor_worker.retrieve_task_context",
        unexpected_retrieval,
    )

    validator = make_validation_agent(resources={})
    result = validator({
        "goal": "Arrange food assistance",
        "analysis": "Food assistance is available.",
        "research_results": [],
    })

    assert result["validation_status"] == "not_found"
    assert "No MCP evidence" in result["validation_reason"]
