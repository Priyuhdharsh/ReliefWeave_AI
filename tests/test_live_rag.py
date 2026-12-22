"""Live integration tests that call the real OpenAI API.

These mirror the offline tests in test_fiass_store.py, test_crag_evaluator.py
and test_crag_router.py, but use real embeddings and a real LLM, so they
check behaviour the fakes cannot (relevance of search results, quality of
the CRAG judgement, query rewriting).

They are skipped automatically unless OPENAI_API_KEY is available (from the
environment or .env) and api.openai.com is reachable.

Run only these:      pytest -m live
Run everything else: pytest -m "not live"
"""
import os
import socket

import pytest
from langchain_core.documents import Document

# Importing env_utils loads the project's .env file.
import src.utils.env_utils  # noqa: F401


def _openai_reachable() -> bool:
    try:
        socket.create_connection(("api.openai.com", 443), timeout=3).close()
        return True
    except OSError:
        return False


pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not os.getenv("OPENAI_API_KEY"),
        reason="OPENAI_API_KEY is not set",
    ),
    pytest.mark.skipif(
        not _openai_reachable(),
        reason="api.openai.com is not reachable",
    ),
]

FOOD_DOCS = [
    Document(page_content="People affected by disasters can submit relief requests."),
    Document(page_content="Volunteers provide food, shelter and medical assistance."),
    Document(page_content="Emergency donations help families affected by natural disasters."),
]


def test_live_vector_store_returns_relevant_document():
    from src.retrieval.vector_store import create_vector_store, similarity_search

    store = create_vector_store(FOOD_DOCS)
    # Only one document is about medical help and shelter, so real embeddings
    # should rank it in the top 2 (a query that shares words like "affected"
    # with several documents would make this check unreliable).
    results = similarity_search(
        store, "Who can give me medical help and shelter?", k=2
    )

    assert 0 < len(results) <= 2
    assert any("Volunteers" in doc.page_content for doc in results)


def test_live_vector_store_save_and_load(tmp_path):
    from src.retrieval.vector_store import (
        create_vector_store,
        load_vector_store,
        save_vector_store,
        similarity_search,
    )

    path = str(tmp_path / "faiss_index")
    save_vector_store(create_vector_store(FOOD_DOCS), path)
    loaded = load_vector_store(path)

    results = similarity_search(
        loaded, "Who can give me medical help and shelter?", k=2
    )
    assert 0 < len(results) <= 2
    assert any("Volunteers" in doc.page_content for doc in results)


def test_live_crag_evaluator_judges_supported_and_unsupported():
    from src.retrieval.crag_evaluator import evaluate_retrieval_quality

    documents = [
        Document(
            page_content=(
                "Local relief centres distribute food packets "
                "to families affected by disasters."
            ),
            metadata={"source": "food_assistance.txt"},
        ),
        Document(
            page_content=(
                "Community volunteers distribute meals "
                "through local food banks."
            ),
            metadata={"source": "food_banks.txt"},
        ),
    ]

    # Both sub-queries are answerable from the documents.
    supported = evaluate_retrieval_quality(
        "Where can people get food assistance?",
        [
            "Where can people get food assistance?",
            "Which organizations distribute food?",
        ],
        documents,
    )
    assert supported.decision in ("correct", "ambiguous")
    assert 0 in supported.supported_sub_queries

    # Nothing in the documents answers this one.
    unsupported = evaluate_retrieval_quality(
        "What is the capital of Mars?",
        ["What is the capital of Mars?"],
        documents,
    )
    assert unsupported.decision == "incorrect"
    assert unsupported.missing_sub_queries == [0]


@pytest.fixture(scope="module")
def live_resources():
    from src.workflows.agentic_rag import initialize_resources

    return initialize_resources()


MISSING_QUERIES = [
    "Where can disaster-affected families collect food assistance?",
    "Which organizations distribute food packets?",
]


def test_live_retrieve_missing_evidence(live_resources):
    from src.workflows.crag_router import retrieve_missing_evidence

    results = retrieve_missing_evidence(
        vector_store=live_resources["vector_store"],
        bm25=live_resources["bm25"],
        docs=live_resources["chunks"],
        missing_queries=MISSING_QUERIES,
    )

    assert len(results) > 0
    scores = [item["hybrid_score"] for item in results]
    assert scores == sorted(scores, reverse=True)
    for item in results:
        assert "document" in item and "hybrid_score" in item


def test_live_rerank_missing_evidence(live_resources):
    from src.workflows.crag_router import (
        rerank_missing_evidence,
        retrieve_missing_evidence,
    )

    retrieved = retrieve_missing_evidence(
        vector_store=live_resources["vector_store"],
        bm25=live_resources["bm25"],
        docs=live_resources["chunks"],
        missing_queries=MISSING_QUERIES,
    )
    reranked = rerank_missing_evidence(
        reranker=live_resources["reranker"],
        query="Where can families get food assistance and food packets?",
        retrieved_results=retrieved,
        top_k=3,
    )

    assert 0 < len(reranked) <= 3
    rerank_scores = [item["rerank_score"] for item in reranked]
    assert rerank_scores == sorted(rerank_scores, reverse=True)
