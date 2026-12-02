from src.retrieval.crag_schema import (
    EvidenceAssessment,
    CRAGEvaluation
)
import pytest
from pydantic import ValidationError

def test_crag_evaluation():

    result = CRAGEvaluation(
        decision="ambiguous",
        reason="Some evidence is missing.",
        supported_sub_queries=[0, 1],
        missing_sub_queries=[2],
        evidence=[
            EvidenceAssessment(
                document_id=0,
                supported_sub_queries=[0, 1]
            )
        ]
    )

    print(result.model_dump())
    
def test_invalid_crag_decision():

    with pytest.raises(ValidationError):

        CRAGEvaluation(
            decision="maybe",
            reason="Some evidence is missing."
        )
def test_negative_document_id():

    with pytest.raises(ValidationError):

        EvidenceAssessment(
            document_id=-1,
            supported_sub_queries=[0]
        )
def test_empty_reason():

    with pytest.raises(ValidationError):

        CRAGEvaluation(
            decision="correct",
            reason=""
        )
def test_unexpected_field():

    with pytest.raises(ValidationError):

        CRAGEvaluation(
            decision="correct",
            reason="Evidence is sufficient.",
            confidence_score=0.95
        )