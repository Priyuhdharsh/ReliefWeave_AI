
import pytest

from src.evaluation.retrieval_benchmark import (
    deduplicate_ids,
    calculate_precision_at_k,
    calculate_recall_at_k,
    calculate_mrr,
    calculate_ndcg_at_k,
)


@pytest.fixture
def relevance_scores():
    return {
        "chunk_1": 2,
        "chunk_2": 1,
        "chunk_3": 0,
        "chunk_4": 2,
    }


def test_deduplicate_ids_preserves_ranking():

    retrieved_ids = [
        "chunk_1",
        "chunk_2",
        "chunk_1",
        "chunk_3",
        "chunk_2",
    ]

    result = deduplicate_ids(retrieved_ids)

    assert result == [
        "chunk_1",
        "chunk_2",
        "chunk_3",
    ]


def test_precision_at_k_removes_duplicates(relevance_scores):

    retrieved_ids = [
        "chunk_1",
        "chunk_1",
        "chunk_2",
        "chunk_3",
    ]

    result = calculate_precision_at_k(
        retrieved_ids,
        relevance_scores,
        k=3,
    )

    assert result == pytest.approx(2 / 3)


def test_recall_at_k_removes_duplicates(relevance_scores):

    retrieved_ids = [
        "chunk_1",
        "chunk_1",
        "chunk_2",
    ]

    result = calculate_recall_at_k(
        retrieved_ids,
        relevance_scores,
        k=5,
    )

    assert result == pytest.approx(2 / 3)


def test_mrr_uses_unique_ranking(relevance_scores):

    retrieved_ids = [
        "chunk_3",
        "chunk_1",
        "chunk_1",
        "chunk_2",
    ]

    result = calculate_mrr(
        retrieved_ids,
        relevance_scores,
        k=5,
    )

    assert result == pytest.approx(1 / 2)


def test_ndcg_is_between_zero_and_one(relevance_scores):

    retrieved_ids = [
        "chunk_1",
        "chunk_1",
        "chunk_2",
        "chunk_4",
    ]

    result = calculate_ndcg_at_k(
        retrieved_ids,
        relevance_scores,
        k=5,
    )

    assert 0.0 <= result <= 1.0


def test_perfect_ranking_has_ndcg_one(relevance_scores):

    retrieved_ids = [
        "chunk_1",
        "chunk_4",
        "chunk_2",
        "chunk_3",
    ]

    result = calculate_ndcg_at_k(
        retrieved_ids,
        relevance_scores,
        k=5,
    )

    assert result == pytest.approx(1.0)


def test_empty_retrieval_returns_zero(relevance_scores):

    assert calculate_precision_at_k(
        [],
        relevance_scores,
        k=5,
    ) == 0.0

    assert calculate_recall_at_k(
        [],
        relevance_scores,
        k=5,
    ) == 0.0

    assert calculate_mrr(
        [],
        relevance_scores,
        k=5,
    ) == 0.0

    assert calculate_ndcg_at_k(
        [],
        relevance_scores,
        k=5,
    ) == 0.0


def test_invalid_k_raises_error(relevance_scores):

    with pytest.raises(ValueError):
        calculate_precision_at_k(
            [],
            relevance_scores,
            k=0,
        )
