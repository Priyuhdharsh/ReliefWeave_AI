
from src.utils.text_utils import tokenize_text
from src.core.config import load_config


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

    semantic_weight = config.hybrid.weights.semantic
    bm25_weight = config.hybrid.weights.bm25

    faiss_results = vector_store.similarity_search_with_score(
        query,
        k=k_semantic
    )

    faiss_scores = {}

    for doc, distance in faiss_results:
        faiss_scores[doc.page_content] = float(distance)

    tokenized_query = tokenize_text(query)

    bm25_all_scores = bm25.get_scores(tokenized_query)

    bm25_ranked_indices = sorted(
        range(len(bm25_all_scores)),
        key=lambda i: bm25_all_scores[i],
        reverse=True
    )

    top_bm25_indices = bm25_ranked_indices[:k_sparse]

    bm25_scores = {}

    for index in top_bm25_indices:
        doc = docs[index]

        bm25_scores[doc.page_content] = float(
            bm25_all_scores[index]
        )

    candidates = {}

    for doc, distance in faiss_results:

        content = doc.page_content

        candidates[content] = {
            "document": doc,
            "faiss_score": distance,
            "bm25_score": None
        }

    for index in top_bm25_indices:

        doc = docs[index]
        content = doc.page_content

        if content not in candidates:
            candidates[content] = {
                "document": doc,
                "faiss_score": None,
                "bm25_score": bm25_all_scores[index]
            }

        else:
            candidates[content]["bm25_score"] = (
                bm25_all_scores[index]
            )

    normalized_faiss = normalize_scores(
        faiss_scores,
        lower_is_better=True
    )

    normalized_bm25 = normalize_scores(
        bm25_scores,
        lower_is_better=False
    )

    hybrid_results = []

    for content, candidate in candidates.items():

        faiss_score = normalized_faiss.get(content, 0.0)
        bm25_score = normalized_bm25.get(content, 0.0)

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

    hybrid_results.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True
    )

    return hybrid_results
