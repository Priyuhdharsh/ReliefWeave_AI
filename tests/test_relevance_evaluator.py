from unittest.mock import MagicMock
import pytest

from langchain_core.documents import Document

from src.evaluation.relevance_evaluator import evaluate_relevance
from src.schemas.self_rag_schema import (
    RelevanceEvaluation,
    RelevanceAssessment
)

def test_evaluate_relevance_success():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = RelevanceEvaluation(
        assessments=[
            RelevanceAssessment(
                document_id=0,
                relevance="relevant",
                reason="Explains volunteer registration."
            ),
            RelevanceAssessment(
                document_id=1,
                relevance="irrelevant",
                reason="Discusses supply distribution."
            )
        ]
    )

    documents = [
        Document(page_content="Volunteers complete registration forms."),
        Document(page_content="Relief supplies reach affected families.")
    ]

    result = evaluate_relevance(
        "How can volunteers register?",
        documents,
        llm
    )

    assert len(result.assessments) == 2
    assert result.assessments[0].relevance == "relevant"
    assert result.assessments[1].relevance == "irrelevant"
    
def test_evaluate_relevance_empty_documents():

    llm = MagicMock()

    result = evaluate_relevance(
        "How can volunteers register?",
        [],
        llm
    )

    assert result.assessments == []
    llm.with_structured_output.assert_not_called()
    
def test_evaluate_relevance_invalid_ids():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.return_value = RelevanceEvaluation(
        assessments=[
            RelevanceAssessment(
                document_id=5,
                relevance="relevant",
                reason="Test assessment."
            )
        ]
    )

    documents = [
        Document(page_content="Volunteer registration details.")
    ]

    with pytest.raises(ValueError):
        evaluate_relevance(
            "How can volunteers register?",
            documents,
            llm
        )
def test_evaluate_relevance_llm_failure():

    llm = MagicMock()
    structured_llm = MagicMock()

    llm.with_structured_output.return_value = structured_llm

    structured_llm.invoke.side_effect = RuntimeError(
        "LLM API failed"
    )

    documents = [
        Document(page_content="Volunteer registration details.")
    ]

    with pytest.raises(RuntimeError):
        evaluate_relevance(
            "How can volunteers register?",
            documents,
            llm
        )