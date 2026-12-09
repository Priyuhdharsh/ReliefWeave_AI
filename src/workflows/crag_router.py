
from src.retrieval.hybrid_retriever import hybrid_search
from src.retrieval.query_rewriter import rewrite_query
from src.retrieval.reranker import rerank_documents


def route_crag_decision(evaluation):
    decision = evaluation.decision

    if decision == "correct":
        return "use_evidence"

    elif decision == "ambiguous":
        return "refine_evidence"

    elif decision == "incorrect":
        return "corrective_retrieval"

    else:
        raise ValueError(
            f"Unknown CRAG decision: {decision}"
        )


def get_missing_sub_queries(
    evaluation,
    sub_queries
):
    missing_queries = [
        sub_queries[index]
        for index in evaluation.missing_sub_queries
    ]

    return missing_queries


def retrieve_missing_evidence(
    vector_store,
    bm25,
    docs,
    missing_queries
):
    all_results = {}

    for query in missing_queries:
        rewritten_query = rewrite_query(query)

        results = hybrid_search(
            vector_store=vector_store,
            bm25=bm25,
            docs=docs,
            query=rewritten_query
        )

        for result in results:
            document = result["document"]
            content = document.page_content

            if content not in all_results:
                all_results[content] = result

            elif (
                result["hybrid_score"]
                > all_results[content]["hybrid_score"]
            ):
                all_results[content] = result

    retrieved_documents = list(all_results.values())

    retrieved_documents.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True
    )

    return retrieved_documents


def rerank_missing_evidence(
    reranker,
    missing_queries=None,
    retrieved_results=None,
    top_k=3,
    query=None
):
    """
    Rerank corrective retrieval results.

    Supports two calling styles:

    1. Production workflow:
       missing_queries=[...]
    
    2. Combined-query usage:
       query="..."
    """

    if retrieved_results is None:
        retrieved_results = []

    if not retrieved_results:
        return []

    # Backward compatibility:
    # Accept either missing_queries or a single combined query.
    if missing_queries is None:
        if query:
            queries_to_rerank = [query]
        else:
            raise ValueError(
                "Either missing_queries or query must be provided."
            )
    else:
        queries_to_rerank = list(missing_queries)

    if not queries_to_rerank:
        return []

    documents = [
        item["document"]
        for item in retrieved_results
    ]

    all_reranked_results = {}

    for current_query in queries_to_rerank:
        print("\nReranking for:", current_query)

        reranked_results = rerank_documents(
            model=reranker,
            query=current_query,
            documents=documents,
            top_k=top_k
        )

        for item in reranked_results:
            document = item["document"]
            content = document.page_content

            if (
                content not in all_reranked_results
                or item["rerank_score"]
                > all_reranked_results[content]["rerank_score"]
            ):
                all_reranked_results[content] = item

    final_results = sorted(
        all_reranked_results.values(),
        key=lambda item: item["rerank_score"],
        reverse=True
    )

    return final_results[:top_k]
