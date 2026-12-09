
"""
ReliefWeave AI - Day 6
Dataset-Level Retrieval Benchmark

Evaluates the reranked retrieval results against ground_truth.json.

Run:
    python -m src.evaluation.retrieval_benchmark
"""

import json
import math
from pathlib import Path
from statistics import mean
from typing import Any

from src.workflows.agentic_rag import (
    initialize_resources,
    build_agentic_graph,
)


# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

GROUND_TRUTH_PATH = PROJECT_ROOT / "ground_truth.json"
REPORT_DIRECTORY = PROJECT_ROOT / "reports"
REPORT_PATH = REPORT_DIRECTORY / "retrieval_benchmark_report.json"

TOP_K = 5
RELEVANCE_THRESHOLD = 1
VALID_RELEVANCE_SCORES = {0, 1, 2}


# ==================================================
# LOAD GROUND TRUTH
# ==================================================

def load_ground_truth(path: Path) -> dict:
    """Load and validate the ground-truth dataset."""

    if not path.exists():
        raise FileNotFoundError(
            f"Ground truth file not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        ground_truth = json.load(file)

    queries = ground_truth.get("queries", [])

    if not queries:
        raise ValueError(
            "No queries found in ground_truth.json"
        )

    for item in queries:
        query_id = item.get("query_id")

        if not query_id:
            raise ValueError(
                "A ground-truth query is missing query_id."
            )

        if not item.get("query"):
            raise ValueError(
                f"Query text missing for {query_id}"
            )

        if not item.get("assessments"):
            raise ValueError(
                f"Assessments missing for {query_id}"
            )

        chunk_ids = [
            assessment["chunk_id"]
            for assessment in item["assessments"]
        ]

        if len(chunk_ids) != len(set(chunk_ids)):
            raise ValueError(
                f"Duplicate ground-truth chunk IDs in {query_id}"
            )

        for assessment in item["assessments"]:
            score = int(assessment["relevance_score"])

            if score not in VALID_RELEVANCE_SCORES:
                raise ValueError(
                    f"Invalid relevance score {score} "
                    f"in query {query_id}"
                )

    return ground_truth


# ==================================================
# DOCUMENT ID EXTRACTION
# ==================================================

def get_chunk_id(document: Any) -> str | None:
    """Extract chunk_id from LangChain document metadata."""

    metadata = getattr(document, "metadata", {}) or {}
    chunk_id = metadata.get("chunk_id")

    return str(chunk_id) if chunk_id else None


def extract_chunk_ids(documents: list) -> list[str]:
    """Extract chunk IDs while preserving ranking order."""

    chunk_ids = []

    for document in documents:
        chunk_id = get_chunk_id(document)

        if chunk_id:
            chunk_ids.append(chunk_id)

    return chunk_ids


def deduplicate_ids(retrieved_ids: list[str]) -> list[str]:
    """
    Remove duplicate IDs while preserving their first occurrence.

    The first occurrence represents the highest-ranked result.
    """

    return list(dict.fromkeys(retrieved_ids))


# ==================================================
# RETRIEVAL METRICS
# ==================================================

def calculate_precision_at_k(
    retrieved_ids: list[str],
    relevance_scores: dict[str, int],
    k: int = TOP_K,
) -> float:
    """Calculate Precision@K using unique retrieved chunk IDs."""

    if k <= 0:
        raise ValueError("K must be greater than zero.")

    unique_ids = deduplicate_ids(retrieved_ids)
    top_k_ids = unique_ids[:k]

    relevant_count = sum(
        1
        for chunk_id in top_k_ids
        if relevance_scores.get(chunk_id, 0)
        >= RELEVANCE_THRESHOLD
    )

    return relevant_count / k


def calculate_recall_at_k(
    retrieved_ids: list[str],
    relevance_scores: dict[str, int],
    k: int = TOP_K,
) -> float:
    """Calculate Recall@K using unique relevant retrieved chunks."""

    if k <= 0:
        raise ValueError("K must be greater than zero.")

    relevant_ids = {
        chunk_id
        for chunk_id, score in relevance_scores.items()
        if score >= RELEVANCE_THRESHOLD
    }

    if not relevant_ids:
        return 0.0

    unique_ids = deduplicate_ids(retrieved_ids)

    retrieved_relevant = sum(
        1
        for chunk_id in unique_ids[:k]
        if chunk_id in relevant_ids
    )

    return retrieved_relevant / len(relevant_ids)


def calculate_mrr(
    retrieved_ids: list[str],
    relevance_scores: dict[str, int],
    k: int = TOP_K,
) -> float:
    """Calculate reciprocal rank of the first relevant result."""

    if k <= 0:
        raise ValueError("K must be greater than zero.")

    unique_ids = deduplicate_ids(retrieved_ids)

    for rank, chunk_id in enumerate(
        unique_ids[:k],
        start=1,
    ):
        if (
            relevance_scores.get(chunk_id, 0)
            >= RELEVANCE_THRESHOLD
        ):
            return 1.0 / rank

    return 0.0


def calculate_dcg(relevance_values: list[int]) -> float:
    """Calculate Discounted Cumulative Gain."""

    score = 0.0

    for rank, relevance in enumerate(
        relevance_values,
        start=1,
    ):
        score += (
            (2 ** relevance - 1)
            / math.log2(rank + 1)
        )

    return score


def calculate_ndcg_at_k(
    retrieved_ids: list[str],
    relevance_scores: dict[str, int],
    k: int = TOP_K,
) -> float:
    """
    Calculate Normalized Discounted Cumulative Gain.

    Uses graded relevance scores: 0, 1, and 2.
    Duplicate retrieved IDs are removed before scoring.
    """

    if k <= 0:
        raise ValueError("K must be greater than zero.")

    unique_ids = deduplicate_ids(retrieved_ids)

    retrieved_relevance = [
        relevance_scores.get(chunk_id, 0)
        for chunk_id in unique_ids[:k]
    ]

    ideal_relevance = sorted(
        relevance_scores.values(),
        reverse=True,
    )[:k]

    dcg = calculate_dcg(retrieved_relevance)
    ideal_dcg = calculate_dcg(ideal_relevance)

    if ideal_dcg == 0:
        return 0.0

    return min(dcg / ideal_dcg, 1.0)


# ==================================================
# EVALUATE ONE QUERY
# ==================================================

def evaluate_single_query(
    app,
    query_data: dict,
) -> dict:
    """
    Run one query through Agentic RAG.

    Benchmark metrics are calculated from the reranked snapshot,
    before CRAG, ISREL, and context distillation modify documents.
    """

    query_id = query_data["query_id"]
    query = query_data["query"]

    relevance_scores = {
        item["chunk_id"]: int(item["relevance_score"])
        for item in query_data["assessments"]
    }

    print("\n" + "=" * 65)
    print(f"Evaluating {query_id}")
    print("Query:", query)
    print("=" * 65)

    # Fresh state for every query.
    initial_state = {
        "query": query,

        # Benchmark-only controls.
        "benchmark_mode": True,
        "benchmark_top_k": TOP_K,
        "reranked_documents": [],

        "requires_retrieval": False,
        "query_type": "",
        "sub_queries": [],
        "essential_sub_queries": [],
        "supplementary_sub_queries": [],
        "documents": [],
        "coverage_report": {},
        "relevance": "",
        "relevance_evaluation": None,
        "support_evaluation": None,
        "usefulness_evaluation": None,
        "answer": "",
        "citation_context": "",
        "references": {},
        "retry_count": 0,
        "route": "",
        "previous_supported_sub_queries": [],
        "new_document_count": 0,
        "evidence_status": "pending",
        "fallback_reason": "",
    }

    # Execute Agentic RAG.
    result = app.invoke(initial_state)

    # Use the snapshot captured immediately after reranking.
    retrieved_documents = result.get("reranked_documents")

    if retrieved_documents is None:
        raise RuntimeError(
            "reranked_documents is missing from graph output. "
            "Apply the reranking snapshot changes in agentic_rag.py."
        )

    # Extract the original ranked IDs.
    raw_retrieved_ids = extract_chunk_ids(
        retrieved_documents
    )

    # Count duplicates before removing them.
    duplicate_count = (
        len(raw_retrieved_ids)
        - len(set(raw_retrieved_ids))
    )

    # Unique IDs preserve ranking order.
    retrieved_ids = deduplicate_ids(
        raw_retrieved_ids
    )

    # Calculate metrics.
    precision = calculate_precision_at_k(
        retrieved_ids,
        relevance_scores,
        TOP_K,
    )

    recall = calculate_recall_at_k(
        retrieved_ids,
        relevance_scores,
        TOP_K,
    )

    mrr = calculate_mrr(
        retrieved_ids,
        relevance_scores,
        TOP_K,
    )

    ndcg = calculate_ndcg_at_k(
        retrieved_ids,
        relevance_scores,
        TOP_K,
    )

    # Find relevant chunks that were not retrieved.
    relevant_ids = {
        chunk_id
        for chunk_id, score in relevance_scores.items()
        if score >= RELEVANCE_THRESHOLD
    }

    missing_relevant_chunks = sorted(
        relevant_ids - set(retrieved_ids)
    )

    query_result = {
        "query_id": query_id,
        "query": query,
        "evaluation_stage": "post_rerank_pre_crag",
        "retrieved_document_count": len(retrieved_documents),
        "retrieved_chunk_ids": retrieved_ids,
        "duplicate_count": duplicate_count,
        "missing_relevant_chunks": missing_relevant_chunks,
        "metrics": {
            "precision_at_5": round(precision, 4),
            "recall_at_5": round(recall, 4),
            "mrr": round(mrr, 4),
            "ndcg_at_5": round(ndcg, 4),
        },
        "agentic_rag": {
            "requires_retrieval": result.get(
                "requires_retrieval", False
            ),
            "evidence_status": result.get(
                "evidence_status", "unknown"
            ),
            "retry_count": result.get("retry_count", 0),
            "relevance": result.get("relevance", "unknown"),
            "answer": result.get("answer", ""),
            "references": result.get("references", {}),
        },
    }

    print("\n---------- QUERY METRICS ----------")
    print("Retrieved documents:", len(retrieved_documents))
    print("Unique chunk IDs:", len(retrieved_ids))
    print("Precision@5:", round(precision, 4))
    print("Recall@5:", round(recall, 4))
    print("MRR:", round(mrr, 4))
    print("nDCG@5:", round(ndcg, 4))
    print("Duplicate chunks:", duplicate_count)
    print("Missing relevant chunks:", missing_relevant_chunks)

    return query_result


# ==================================================
# DATASET-LEVEL EVALUATION
# ==================================================

def calculate_dataset_metrics(
    query_results: list[dict],
) -> dict:
    """Calculate macro-average metrics across all queries."""

    if not query_results:
        raise ValueError(
            "No query results available for aggregation."
        )

    metric_names = [
        "precision_at_5",
        "recall_at_5",
        "mrr",
        "ndcg_at_5",
    ]

    aggregate_metrics = {}

    for metric_name in metric_names:
        values = [
            item["metrics"][metric_name]
            for item in query_results
        ]

        aggregate_metrics[metric_name] = round(
            mean(values),
            4,
        )

    return aggregate_metrics


# ==================================================
# SAVE BENCHMARK REPORT
# ==================================================

def save_benchmark_report(report: dict) -> None:
    """Save the complete benchmark report as JSON."""

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    with REPORT_PATH.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
        )

    print("\nBenchmark report saved:")
    print(REPORT_PATH)


# ==================================================
# PRINT FINAL SUMMARY
# ==================================================

def print_final_summary(report: dict) -> None:

    print("\n\n")
    print("=" * 65)
    print("RELIEFWEAVE AI - DATASET RETRIEVAL BENCHMARK")
    print("=" * 65)

    print(
        "\nTotal queries evaluated:",
        report["total_queries"],
    )

    print("\nDATASET-LEVEL METRICS")

    for metric, value in report["aggregate_metrics"].items():
        print(f"{metric:<20}: {value:.4f}")

    print("\nQUERY-WISE RESULTS")

    for item in report["query_results"]:
        metrics = item["metrics"]

        print(
            f"\n{item['query_id']} | "
            f"P@5: {metrics['precision_at_5']:.4f} | "
            f"R@5: {metrics['recall_at_5']:.4f} | "
            f"MRR: {metrics['mrr']:.4f} | "
            f"nDCG@5: {metrics['ndcg_at_5']:.4f}"
        )

    print("\n" + "=" * 65)


# ==================================================
# MAIN
# ==================================================

def main():

    print("\nStarting ReliefWeave AI benchmark...")

    # 1. Load ground-truth dataset.
    ground_truth = load_ground_truth(
        GROUND_TRUTH_PATH
    )

    queries = ground_truth["queries"]

    print(
        "\nGround-truth queries loaded:",
        len(queries),
    )

    # 2. Initialize resources only once.
    resources = initialize_resources()

    print("\nAll resources initialized.")

    # 3. Build Agentic RAG graph once.
    app = build_agentic_graph(resources)

    print("\nAgentic RAG graph created.")

    # 4. Evaluate all ground-truth queries.
    query_results = []

    for query_data in queries:
        result = evaluate_single_query(
            app=app,
            query_data=query_data,
        )

        query_results.append(result)

    # 5. Aggregate metrics.
    aggregate_metrics = calculate_dataset_metrics(
        query_results
    )

    # 6. Build final report.
    report = {
        "project": "ReliefWeave AI",
        "dataset_version": ground_truth.get(
            "dataset_version", "unknown"
        ),
        "total_queries": len(query_results),
        "top_k": TOP_K,
        "relevance_threshold": RELEVANCE_THRESHOLD,
        "evaluation_stage": "post_rerank_pre_crag",
        "retrieval_mode": "benchmark_forced_retrieval",
        "aggregate_metrics": aggregate_metrics,
        "query_results": query_results,
    }

    # 7. Save report.
    save_benchmark_report(report)

    # 8. Display summary.
    print_final_summary(report)


if __name__ == "__main__":
    main()
