
from typing import Dict, Any

from src.utils.text_utils import tokenize_text
from src.core.config import load_config


def get_document_key(doc):
    """
    Generate a stable identity for a document.
    """
    metadata = doc.metadata or {}

    doc_id = metadata.get("doc_id") or metadata.get("id")

    if doc_id is not None:
        return str(doc_id)

    source = metadata.get("source")
    chunk_index = metadata.get("chunk_index")

    if source is not None and chunk_index is not None:
        return f"{source}:{chunk_index}"

    return doc.page_content.strip().lower()


def normalize_scores(scores, lower_is_better=False):
    """
    Normalize scores between 0 and 1.
    """
    if not scores:
        return {}

    min_score = min(scores.values())
    max_score = max(scores.values())

    if max_score == min_score:
        return {
            key: 1.0
            for key in scores
        }

    normalized = {}

    for key, score in scores.items():
        if lower_is_better:
            normalized[key] = (
                (max_score - score) / (max_score - min_score)
            )
        else:
            normalized[key] = (
                (score - min_score) / (max_score - min_score)
            )

    return normalized


def hybrid_search(
    vector_store,
    bm25,
    docs,
    query,
    k_semantic=None,
    k_sparse=None
):
    """
    Perform hybrid retrieval using FAISS and BM25.
    """

    config = load_config()

    if k_semantic is None:
        k_semantic = config.hybrid.k_semantic

    if k_sparse is None:
        k_sparse = config.hybrid.k_sparse

    if k_semantic <= 0 or k_sparse <= 0:
        raise ValueError("Retrieval K values must be greater than zero.")

    semantic_weight = config.hybrid.weights.semantic
    bm25_weight = config.hybrid.weights.bm25

    # --------------------------------
    # 1. FAISS SEMANTIC RETRIEVAL
    # --------------------------------

    faiss_results = vector_store.similarity_search_with_score(
        query,
        k=k_semantic
    )

    faiss_scores = {}

    candidates = {}

    for doc, distance in faiss_results:

        doc_key = get_document_key(doc)

        faiss_scores[doc_key] = float(distance)

        candidates[doc_key] = {
            "document": doc,
            "faiss_score": float(distance),
            "bm25_score": None
        }

    # --------------------------------
    # 2. BM25 SPARSE RETRIEVAL
    # --------------------------------

    tokenized_query = tokenize_text(query)

    bm25_all_scores = bm25.get_scores(tokenized_query)

    if len(bm25_all_scores) != len(docs):
        raise ValueError(
            "BM25 scores and documents have different lengths. "
            "Ensure BM25 index and docs use the same document order."
        )

    bm25_ranked_indices = sorted(
        range(len(bm25_all_scores)),
        key=lambda index: bm25_all_scores[index],
        reverse=True
    )

    top_bm25_indices = bm25_ranked_indices[:k_sparse]

    bm25_scores = {}

    for index in top_bm25_indices:

        doc = docs[index]
        doc_key = get_document_key(doc)

        score = float(bm25_all_scores[index])

        bm25_scores[doc_key] = score

        if doc_key not in candidates:

            candidates[doc_key] = {
                "document": doc,
                "faiss_score": None,
                "bm25_score": score
            }

        else:

            candidates[doc_key]["bm25_score"] = score

    # --------------------------------
    # 3. SCORE NORMALIZATION
    # --------------------------------

    normalized_faiss = normalize_scores(
        faiss_scores,
        lower_is_better=True
    )

    normalized_bm25 = normalize_scores(
        bm25_scores,
        lower_is_better=False
    )

    # --------------------------------
    # 4. HYBRID SCORE CALCULATION
    # --------------------------------

    hybrid_results = []

    for doc_key, candidate in candidates.items():

        faiss_score = normalized_faiss.get(
            doc_key,
            0.0
        )

        bm25_score = normalized_bm25.get(
            doc_key,
            0.0
        )

        hybrid_score = (
            semantic_weight * faiss_score
            +
            bm25_weight * bm25_score
        )

        hybrid_results.append({
            "document": candidate["document"],
            "faiss_score": faiss_score,
            "bm25_score": bm25_score,
            "hybrid_score": hybrid_score
        })

    # --------------------------------
    # 5. FINAL RANKING
    # --------------------------------

    hybrid_results.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True
    )

    return hybrid_results
