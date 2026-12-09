from unittest.mock import MagicMock
import pytest

from src.evaluation.usefulness_evaluator import evaluate_usefulness
from src.schemas.self_rag_schema import UsefulnessEvaluation

def test_evaluate_usefulness_success():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = UsefulnessEvaluation(
        usefulness="useful",
        reason="The answer directly explains the registration process.",
        missing_information=[]
    )

    result = evaluate_usefulness(
        "How can volunteers register?",
        "Volunteers can register by completing the registration form.",
        llm
    )

    assert result.usefulness == "useful"
    assert result.missing_information == []
def test_evaluate_usefulness_partially_useful():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = UsefulnessEvaluation(
        usefulness="partially_useful",
        reason="The answer mentions registration but misses required details.",
        missing_information=["Required documents"]
    )

    result = evaluate_usefulness(
        "How can volunteers register and what documents are required?",
        "Volunteers can register using the registration form.",
        llm
    )

    assert result.usefulness == "partially_useful"
    assert len(result.missing_information) == 1
def test_evaluate_usefulness_not_useful():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = UsefulnessEvaluation(
        usefulness="not_useful",
        reason="The answer does not address the registration question.",
        missing_information=["Volunteer registration instructions"]
    )

    result = evaluate_usefulness(
        "How can volunteers register?",
        "Volunteering helps society.",
        llm
    )

    assert result.usefulness == "not_useful"
    
def test_evaluate_usefulness_empty_answer():

    llm = MagicMock()

    result = evaluate_usefulness(
        "How can volunteers register?",
        "",
        llm
    )

    assert result.usefulness == "not_useful"
    llm.with_structured_output.assert_not_called()

def test_evaluate_usefulness_invalid_response():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = UsefulnessEvaluation(
        usefulness="not_useful",
        reason="The answer does not address the question.",
        missing_information=[]
    )

    with pytest.raises(ValueError):
        evaluate_usefulness(
            "How can volunteers register?",
            "Volunteering helps society.",
            llm
        )
def test_evaluate_usefulness_llm_failure():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.side_effect = RuntimeError(
        "LLM API failed"
    )

    with pytest.raises(RuntimeError):
        evaluate_usefulness(
            "How can volunteers register?",
            "Volunteers can register online.",
            llm
        )