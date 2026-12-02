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
    query,
    retrieved_results,
    top_k=3
):

    documents = [
        item["document"]
        for item in retrieved_results
    ]

    reranked_results = rerank_documents(
        model=reranker,
        query=query,
        documents=documents,
        top_k=top_k
    )

    return reranked_results
