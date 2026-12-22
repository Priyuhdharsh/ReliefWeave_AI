import pytest

pytestmark = pytest.mark.usefixtures("offline_ai")


from langchain_core.documents import Document

from src.retrieval.crag_evaluator import (
    evaluate_retrieval_quality
)

def test_crag_evaluator():

    query = "Where can people get food assistance?"

    sub_queries = [
        "Where can people get food assistance?",
        "Which organizations distribute food?"
    ]

    documents = [
        Document(
            page_content=(
                "Local relief centres distribute food packets "
                "to families affected by disasters."
            ),
            metadata={"source": "food_assistance.txt"}
        ),
        Document(
            page_content=(
                "Community volunteers distribute meals "
                "through local food banks."
            ),
            metadata={"source": "food_banks.txt"}
        )
    ]

    result = evaluate_retrieval_quality(
        query,
        sub_queries,
        documents
    )

    print(result.model_dump())

    assert result.decision in [
        "correct",
        "ambiguous",
        "incorrect"
    ]