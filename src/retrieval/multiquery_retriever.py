
from src.retrieval.hybrid_retriever import hybrid_search
from src.retrieval.query_decomposer import decompose_query
from src.retrieval.reranker import rerank_documents


def multi_query_retrieve(
    query,
    vector_store,
    bm25,
    docs
):

    sub_queries = decompose_query(query)

    all_results = []

    for sub_query in sub_queries:

        print("\nSub-query:", sub_query)

        results = hybrid_search(
            vector_store=vector_store,
            bm25=bm25,
            docs=docs,
            query=sub_query
        )

        print("Retrieved count:", len(results))

        for item in results:

            print("Hybrid Score:", item["hybrid_score"])
            print("Document:", item["document"].page_content[:100])
            print("-" * 40)

            item["sub_query"] = sub_query
            all_results.append(item)

    unique_results = deduplicate_documents(all_results)

    print("\nUnique retrieved documents:", len(unique_results))

    return unique_results


def deduplicate_documents(results):

    unique_documents = {}

    for item in results:

        document = item["document"]
        content = document.page_content

        if content not in unique_documents:

            unique_documents[content] = {
                "document": document,
                "retrieval_matches": []
            }

        unique_documents[content]["retrieval_matches"].append({
            "sub_query": item["sub_query"],
            "hybrid_score": item["hybrid_score"]
        })

    return list(unique_documents.values())



def rerank_multi_query_results(
    results,
    reranker,
    top_k_per_query=1
):

    reranked_documents = {}

    # Collect unique sub-queries
    sub_queries = set()

    for item in results:
        for match in item["retrieval_matches"]:
            sub_queries.add(match["sub_query"])

    # Rerank documents separately for each sub-query
    for sub_query in sub_queries:

        print("\nReranking for:", sub_query)

        matching_documents = []

        for item in results:

            for match in item["retrieval_matches"]:

                if match["sub_query"] == sub_query:
                    matching_documents.append(item["document"])
                    break

        # Rerank using the individual sub-query
        ranked_results = rerank_documents(
            model=reranker,
            query=sub_query,
            documents=matching_documents,
            top_k=top_k_per_query
        )

        # Merge results and remove duplicate documents
        for ranked_item in ranked_results:

            document = ranked_item["document"]
            content = document.page_content

            if content not in reranked_documents:

                reranked_documents[content] = {
                    "document": document,
                    "rerank_matches": []
                }

            reranked_documents[content]["rerank_matches"].append({
                "sub_query": sub_query,
                "rerank_score": ranked_item["rerank_score"]
            })

    return list(reranked_documents.values())
