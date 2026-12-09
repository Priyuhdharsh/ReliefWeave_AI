
import pytest

from src.agents.agent_executor import evaluate_evidence_status


class MockResponse:

    def __init__(self, content):
        self.content = content


class MockLLM:

    def __init__(self, response):
        self.response = response
        self.received_prompt = None

    def invoke(self, prompt):
        self.received_prompt = prompt
        return MockResponse(self.response)


@pytest.mark.parametrize(
    "task, retrieved_context, answer, expected_status",
    [
        (
            "Find food assistance centers",
            "Food assistance is available at designated relief centres.",
            "Food assistance is available at designated relief centres.",
            "supported"
        ),
        (
            "Find food assistance centers and contact details",
            "Food assistance is available at designated relief centres.",
            "Food assistance is available at relief centres. "
            "Their contact number is 9876543210.",
            "partially_supported"
        ),
        (
            "Find government agencies providing food assistance",
            "Volunteers coordinate emergency food distribution.",
            "No government agencies are mentioned in the documents.",
            "not_found"
        )
    ]
)
def test_evaluate_evidence_status(
    task,
    retrieved_context,
    answer,
    expected_status
):

    mock_llm = MockLLM(expected_status)

    result = evaluate_evidence_status(
        task=task,
        retrieved_context=retrieved_context,
        answer=answer,
        llm=mock_llm
    )

    assert result == expected_status
    assert mock_llm.received_prompt is not None
    assert task in mock_llm.received_prompt
    assert retrieved_context in mock_llm.received_prompt
    assert answer in mock_llm.received_prompt


def test_evaluate_evidence_status_rejects_invalid_response():

    mock_llm = MockLLM("invalid_status")

    with pytest.raises(ValueError):

        evaluate_evidence_status(
            task="Find food assistance",
            retrieved_context="Food assistance is available.",
            answer="Food assistance is available.",
            llm=mock_llm
        )
