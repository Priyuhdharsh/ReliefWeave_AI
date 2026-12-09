
from langchain_core.documents import Document

from src.retrieval.retrieval_evaluator import (
    evaluate_retrieval_coverage,
    evaluate_retrieval_metrics,
)


def test_retrieval_coverage():

    documents = [
        Document(
            page_content="Food assistance programs provide food supplies."
        ),
        Document(
            page_content="Organizations coordinate emergency volunteers."
        )
    ]

    sub_queries = [
        "Food assistance programs",
        "Emergency volunteers"
    ]

    report = evaluate_retrieval_coverage(
        sub_queries,
        documents
    )

    assert report["Food assistance programs"]["status"] == "covered"

    assert report["Emergency volunteers"]["status"] == "covered"


def test_retrieval_metrics():

    doc1 = Document(
        page_content="Food assistance",
        metadata={"doc_id": "doc1"}
    )

    doc2 = Document(
        page_content="Emergency volunteers",
        metadata={"doc_id": "doc2"}
    )

    doc3 = Document(
        page_content="Relief centres",
        metadata={"doc_id": "doc3"}
    )

    retrieved_documents = [doc1, doc2, doc3]

    relevant_documents = [doc2, doc3]

    metrics = evaluate_retrieval_metrics(
        retrieved_documents,
        relevant_documents,
        k=3
    )

    assert metrics["precision_at_k"] == 2 / 3

    assert metrics["recall_at_k"] == 1.0

    assert metrics["mrr"] == 0.5
