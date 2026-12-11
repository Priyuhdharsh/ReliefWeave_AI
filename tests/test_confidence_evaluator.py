
import pytest

from src.evaluation.confidence_evaluator import evaluate_confidence
from src.schemas.self_rag_schema import (
    RelevanceAssessment,
    RelevanceEvaluation,
    SupportEvaluation,
    UsefulnessEvaluation
)
from src.schemas.crag_schema import CRAGEvaluation


@pytest.fixture
def relevant_evaluation():
    return RelevanceEvaluation(
        assessments=[
            RelevanceAssessment(
                document_id=0,
                relevance="relevant",
                reason="Directly related to the query."
            )
        ]
    )


@pytest.fixture
def correct_crag_evaluation():
    return CRAGEvaluation(
        decision="correct",
        reason="All essential subqueries are supported.",
        supported_sub_queries=[0, 1],
        missing_sub_queries=[],
        evidence=[]
    )


@pytest.fixture
def supported_evaluation():
    return SupportEvaluation(
        support_status="supported",
        reason="All factual claims are supported.",
        unsupported_claims=[]
    )


@pytest.fixture
def useful_evaluation():
    return UsefulnessEvaluation(
        usefulness="useful",
        reason="The answer addresses the user's query.",
        missing_information=[]
    )


def test_high_confidence(
    relevant_evaluation,
    correct_crag_evaluation,
    supported_evaluation,
    useful_evaluation
):
    result = evaluate_confidence(
        relevant_evaluation,
        correct_crag_evaluation,
        supported_evaluation,
        useful_evaluation
    )

    assert result["confidence"] == "high"
    assert result["decision"] == "accept"


def test_medium_confidence_with_ambiguous_crag(
    relevant_evaluation,
    supported_evaluation,
    useful_evaluation
):
    crag = CRAGEvaluation(
        decision="ambiguous",
        reason="Some essential evidence is missing.",
        supported_sub_queries=[0],
        missing_sub_queries=[1],
        evidence=[]
    )

    result = evaluate_confidence(
        relevant_evaluation,
        crag,
        supported_evaluation,
        useful_evaluation
    )

    assert result["confidence"] == "medium"
    assert result["decision"] == "review"


def test_low_confidence_when_answer_unsupported(
    relevant_evaluation,
    correct_crag_evaluation,
    useful_evaluation
):
    support = SupportEvaluation(
        support_status="unsupported",
        reason="Claims are not supported by evidence.",
        unsupported_claims=["Unsupported claim"]
    )

    result = evaluate_confidence(
        relevant_evaluation,
        correct_crag_evaluation,
        support,
        useful_evaluation
    )

    assert result["confidence"] == "low"
    assert result["decision"] == "fallback"


def test_low_confidence_when_answer_not_useful(
    relevant_evaluation,
    correct_crag_evaluation,
    supported_evaluation
):
    usefulness = UsefulnessEvaluation(
        usefulness="not_useful",
        reason="The answer does not address the query.",
        missing_information=["Requested information"]
    )

    result = evaluate_confidence(
        relevant_evaluation,
        correct_crag_evaluation,
        supported_evaluation,
        usefulness
    )

    assert result["confidence"] == "low"
    assert result["decision"] == "fallback"


def test_low_confidence_when_evaluation_missing(
    relevant_evaluation,
    correct_crag_evaluation,
    supported_evaluation
):
    result = evaluate_confidence(
        relevant_evaluation,
        correct_crag_evaluation,
        supported_evaluation,
        None
    )

    assert result["confidence"] == "low"
    assert result["decision"] == "fallback"


def test_low_confidence_when_no_relevant_documents(
    correct_crag_evaluation,
    supported_evaluation,
    useful_evaluation
):
    relevance = RelevanceEvaluation(assessments=[])

    result = evaluate_confidence(
        relevance,
        correct_crag_evaluation,
        supported_evaluation,
        useful_evaluation
    )

    assert result["confidence"] == "low"
    assert result["decision"] == "fallback"


def test_medium_confidence_when_partially_supported(
    relevant_evaluation,
    correct_crag_evaluation,
    useful_evaluation
):
    support = SupportEvaluation(
        support_status="partially_supported",
        reason="Some claims are unsupported.",
        unsupported_claims=["Missing evidence"]
    )

    result = evaluate_confidence(
        relevant_evaluation,
        correct_crag_evaluation,
        support,
        useful_evaluation
    )

    assert result["confidence"] == "medium"
    assert result["decision"] == "review"
