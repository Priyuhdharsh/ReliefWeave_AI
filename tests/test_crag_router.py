import pytest

pytestmark = pytest.mark.usefixtures("offline_ai")



from src.schemas.crag_schema import CRAGEvaluation
from src.workflows.crag_router import route_crag_decision
from src.workflows.crag_router import (
    route_crag_decision,
    get_missing_sub_queries
)
from src.workflows.agentic_rag import initialize_resources
from src.workflows.crag_router import retrieve_missing_evidence


def test_correct_decision():

    evaluation = CRAGEvaluation(
        decision="correct",
        reason="All subqueries are supported."
    )

    result = route_crag_decision(evaluation)

    assert result == "use_evidence"


def test_ambiguous_decision():

    evaluation = CRAGEvaluation(
        decision="ambiguous",
        reason="Some subqueries are missing.",
        supported_sub_queries=[0],
        missing_sub_queries=[1]
    )

    result = route_crag_decision(evaluation)

    assert result == "refine_evidence"


def test_incorrect_decision():

    evaluation = CRAGEvaluation(
        decision="incorrect",
        reason="No sufficient supporting evidence found."
    )

    result = route_crag_decision(evaluation)

    assert result == "corrective_retrieval"
def test_get_missing_sub_queries():

    evaluation = CRAGEvaluation(
        decision="ambiguous",
        reason="Some subqueries are missing.",
        supported_sub_queries=[0],
        missing_sub_queries=[1, 2]
    )

    sub_queries = [
        "Where can people get food?",
        "Which organizations distribute food?",
        "What documents are required?"
    ]

    result = get_missing_sub_queries(
        evaluation,
        sub_queries
    )

    assert result == [
        "Which organizations distribute food?",
        "What documents are required?"
    ]
    
    
def test_retrieve_missing_evidence():

    resources = initialize_resources()

    missing_queries = [
        "Where can disaster-affected families collect food assistance?",
        "Which organizations distribute food packets?"
    ]

    results = retrieve_missing_evidence(
        vector_store=resources["vector_store"],
        bm25=resources["bm25"],
        docs=resources["chunks"],
        missing_queries=missing_queries
    )

    print("\n========== CRAG CORRECTIVE RETRIEVAL ==========")

    for item in results:
        print("\nDocument:", item["document"].page_content)
        print("Hybrid score:", item["hybrid_score"])

    assert isinstance(results, list)

    for item in results:
        assert "document" in item
        assert "hybrid_score" in item
        
def test_rerank_missing_evidence():

    from src.workflows.agentic_rag import initialize_resources
    from src.workflows.crag_router import (
        retrieve_missing_evidence,
        rerank_missing_evidence
    )

    resources = initialize_resources()

    missing_queries = [
        "Where can disaster-affected families collect food assistance?",
        "Which organizations distribute food packets?"
    ]

    retrieved_results = retrieve_missing_evidence(
        vector_store=resources["vector_store"],
        bm25=resources["bm25"],
        docs=resources["chunks"],
        missing_queries=missing_queries
    )

    reranked_results = rerank_missing_evidence(
        reranker=resources["reranker"],
        query="Where can families get food assistance and food packets?",
        retrieved_results=retrieved_results,
        top_k=3
    )

    print("\n===== CRAG RERANKED RESULTS =====")

    for item in reranked_results:
        print(item)

    assert isinstance(reranked_results, list)
    assert len(reranked_results) <= 3
