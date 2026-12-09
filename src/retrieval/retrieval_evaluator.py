
import json
import math

from pathlib import Path
from typing import Sequence

from langchain_core.documents import Document


def _get_document_key(doc: Document) -> str:
    """Return a stable document identity."""

    metadata = doc.metadata or {}

    chunk_id = metadata.get("chunk_id")

    if chunk_id is not None:
        return str(chunk_id)

    doc_id = metadata.get("doc_id") or metadata.get("id")

    if doc_id is not None:
        return str(doc_id)

    source = metadata.get("source")
    chunk_index = metadata.get("chunk_index")

    if source is not None and chunk_index is not None:
        return f"{source}:{chunk_index}"

    return doc.page_content.strip().lower()


def _unique_documents(documents):
    """Remove duplicate documents while preserving ranking order."""

    unique = []
    seen = set()

    for doc in documents:
        key = _get_document_key(doc)

        if key not in seen:
            seen.add(key)
            unique.append(doc)

    return unique


def evaluate_retrieval_coverage(sub_queries, documents):

    coverage_report = {}

    document_contents = [
        doc.page_content.lower()
        for doc in documents
    ]

    for query in sub_queries:

        query_words = set(query.lower().split())

        matching_documents = []
        best_match_ratio = 0.0

        for doc, content in zip(documents, document_contents):

            document_words = set(content.split())

            matching_words = query_words.intersection(
                document_words
            )

            match_ratio = (
                len(matching_words) / len(query_words)
                if query_words else 0.0
            )

            best_match_ratio = max(
                best_match_ratio,
                match_ratio
            )

            if match_ratio >= 0.20:
                matching_documents.append({
                    "document": doc,
                    "match_ratio": match_ratio,
                    "matching_words": list(matching_words)
                })

        if best_match_ratio >= 0.50:
            status = "covered"

        elif best_match_ratio >= 0.20:
            status = "partially_covered"

        else:
            status = "not_covered"

        coverage_report[query] = {
            "status": status,
            "matching_documents": matching_documents,
            "matching_count": len(matching_documents),
            "best_match_ratio": best_match_ratio
        }

    return coverage_report


def precision_at_k(
    retrieved_documents: Sequence[Document],
    relevant_documents: Sequence[Document],
    k: int = 5
) -> float:

    if k <= 0:
        raise ValueError("k must be greater than zero")

    retrieved = _unique_documents(retrieved_documents)[:k]

    relevant_keys = {
        _get_document_key(doc)
        for doc in relevant_documents
    }

    relevant_count = sum(
        1 for doc in retrieved
        if _get_document_key(doc) in relevant_keys
    )

    return relevant_count / k


def recall_at_k(
    retrieved_documents: Sequence[Document],
    relevant_documents: Sequence[Document],
    k: int = 5
) -> float:

    if k <= 0:
        raise ValueError("k must be greater than zero")

    relevant_keys = {
        _get_document_key(doc)
        for doc in relevant_documents
    }

    if not relevant_keys:
        return 0.0

    retrieved = _unique_documents(retrieved_documents)[:k]

    retrieved_keys = {
        _get_document_key(doc)
        for doc in retrieved
    }

    return len(retrieved_keys & relevant_keys) / len(relevant_keys)


def mean_reciprocal_rank(
    retrieved_documents: Sequence[Document],
    relevant_documents: Sequence[Document]
) -> float:
    """Calculate reciprocal rank for a single query."""

    relevant_keys = {
        _get_document_key(doc)
        for doc in relevant_documents
    }

    if not relevant_keys:
        return 0.0

    retrieved = _unique_documents(retrieved_documents)

    for rank, doc in enumerate(retrieved, start=1):

        if _get_document_key(doc) in relevant_keys:
            return 1.0 / rank

    return 0.0


def ndcg_at_k(
    retrieved_documents: Sequence[Document],
    relevance_scores: dict,
    k: int = 5
) -> float:
    """Calculate Normalized Discounted Cumulative Gain."""

    if k <= 0:
        raise ValueError("k must be greater than zero")

    retrieved = _unique_documents(retrieved_documents)[:k]

    def dcg(scores):
        return sum(
            (2 ** score - 1) / math.log2(rank + 1)
            for rank, score in enumerate(scores, start=1)
        )

    actual_scores = [
        relevance_scores.get(_get_document_key(doc), 0)
        for doc in retrieved
    ]

    ideal_scores = sorted(
        relevance_scores.values(),
        reverse=True
    )[:k]

    actual_dcg = dcg(actual_scores)
    ideal_dcg = dcg(ideal_scores)

    if ideal_dcg == 0:
        return 0.0

    return actual_dcg / ideal_dcg


def load_ground_truth(path="ground_truth.json"):
    """Load and validate the query-wise ground truth dataset."""

    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Ground truth file not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data.get("queries"), list):
        raise ValueError("Ground truth must contain a queries list")

    ground_truth = {}

    for query_data in data["queries"]:

        query_id = query_data["query_id"]

        if query_id in ground_truth:
            raise ValueError(f"Duplicate query ID: {query_id}")

        relevance_scores = {}

        for assessment in query_data["assessments"]:

            chunk_id = assessment["chunk_id"]
            score = assessment["relevance_score"]

            if score not in (0, 1, 2):
                raise ValueError(
                    f"Invalid relevance score for {chunk_id}: {score}"
                )

            if chunk_id in relevance_scores:
                raise ValueError(
                    f"Duplicate chunk ID in {query_id}: {chunk_id}"
                )

            relevance_scores[chunk_id] = score

        ground_truth[query_id] = {
            "query": query_data["query"],
            "relevance_scores": relevance_scores
        }

    return ground_truth


def evaluate_query_against_ground_truth(
    retrieved_documents: Sequence[Document],
    query_id: str,
    ground_truth: dict,
    k: int = 5,
    relevance_threshold: int = 1
) -> dict:
    """Evaluate one query using graded ground-truth labels."""

    if query_id not in ground_truth:
        raise KeyError(f"Unknown query ID: {query_id}")

    if relevance_threshold not in (1, 2):
        raise ValueError("relevance_threshold must be 1 or 2")

    relevance_scores = ground_truth[query_id]["relevance_scores"]

    relevant_chunk_ids = {
        chunk_id
        for chunk_id, score in relevance_scores.items()
        if score >= relevance_threshold
    }

    relevant_documents = [
        Document(
            page_content="",
            metadata={"chunk_id": chunk_id}
        )
        for chunk_id in relevant_chunk_ids
    ]

    retrieved = _unique_documents(retrieved_documents)

    metrics = {
        "query_id": query_id,
        "query": ground_truth[query_id]["query"],
        "precision_at_k": precision_at_k(
            retrieved, relevant_documents, k
        ),
        "recall_at_k": recall_at_k(
            retrieved, relevant_documents, k
        ),
        "mrr": mean_reciprocal_rank(
            retrieved, relevant_documents
        ),
        "ndcg_at_k": ndcg_at_k(
            retrieved, relevance_scores, k
        ),
        "k": k
    }

    return metrics


def evaluate_retrieval_metrics(
    retrieved_documents: Sequence[Document],
    relevant_documents: Sequence[Document],
    k: int = 5
) -> dict:
    """Evaluate binary relevance metrics for one query."""

    precision = precision_at_k(
        retrieved_documents, relevant_documents, k
    )

    recall = recall_at_k(
        retrieved_documents, relevant_documents, k
    )

    mrr = mean_reciprocal_rank(
        retrieved_documents, relevant_documents
    )

    metrics = {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "mrr": mrr,
        "k": k
    }

    return metrics
