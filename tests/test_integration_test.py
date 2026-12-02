
from pathlib import Path

# Ingestion
from src.ingestion.loader import load_txt
from src.ingestion.splitter import split_documents

# Retrieval
from src.retrieval.vector_store import create_vector_store
from src.retrieval.bm25_retriever import create_bm25_index
from src.retrieval.reranker import load_reranker

# Multi-query retrieval
from src.retrieval.multiquery_retriever import (
    multi_query_retrieve,
    rerank_multi_query_results
)

# Post-retrieval
from src.retrieval.context_distiller import distill_context
from src.retrieval.citation import generate_citations


def main():

    # --------------------------------------------------
    # STEP 1: DOCUMENT INGESTION
    # --------------------------------------------------

    project_root = Path(__file__).resolve().parents[1]
    data_path = project_root / "data" / "documents"

    files = sorted(data_path.glob("*.txt"))

    if not files:
        raise FileNotFoundError(
            f"No TXT documents found in {data_path}"
        )

    print("\n========== DOCUMENT INGESTION ==========\n")

    documents = []

    for file in files:

        doc = load_txt(str(file))
        documents.append(doc)

        print("Loaded:", file.name)

    print("\nTotal documents loaded:", len(documents))

    # --------------------------------------------------
    # STEP 2: CHUNKING
    # --------------------------------------------------

    print("\n========== DOCUMENT CHUNKING ==========\n")

    chunks = split_documents(documents)

    print("Total chunks:", len(chunks))

    for chunk in chunks:

        print("Source:", chunk.metadata["source"])
        print("Content:", chunk.page_content[:100])
        print("-" * 50)

    # --------------------------------------------------
    # STEP 3: CREATE FAISS VECTOR STORE
    # --------------------------------------------------

    print("\n========== FAISS VECTOR STORE ==========\n")

    vector_store = create_vector_store(chunks)

    print("FAISS vector store created successfully.")

    # --------------------------------------------------
    # STEP 4: CREATE BM25 INDEX
    # --------------------------------------------------

    print("\n========== BM25 INDEX ==========\n")

    bm25 = create_bm25_index(chunks)

    print("BM25 index created successfully.")

    # --------------------------------------------------
    # STEP 5: MULTI-QUERY RETRIEVAL
    # --------------------------------------------------

    print("\n========== MULTI-QUERY RETRIEVAL ==========\n")

    query = (
        "How can disaster-affected families "
        "receive food, clean water and medical assistance?"
    )

    multi_query_results = multi_query_retrieve(
        query=query,
        vector_store=vector_store,
        bm25=bm25,
        docs=chunks
    )

    if not multi_query_results:
        raise RuntimeError(
            "Multi-query retrieval returned no results."
        )

    print(
        "\nUnique retrieved documents:",
        len(multi_query_results)
    )

    for item in multi_query_results:

        print("Document:", item["document"].page_content)
        print("Retrieval matches:", item["retrieval_matches"])
        print("-" * 50)

    # --------------------------------------------------
    # STEP 6: SUB-QUERY-AWARE RERANKING
    # --------------------------------------------------

    print("\n========== RERANKING ==========\n")

    reranker = load_reranker()

    final_results = rerank_multi_query_results(
        results=multi_query_results,
        reranker=reranker,
        top_k_per_query=1
    )

    if not final_results:
        raise RuntimeError(
            "Reranking returned no results."
        )

    for item in final_results:

        print("Document:", item["document"].page_content)

        for match in item["rerank_matches"]:

            print("Sub-query:", match["sub_query"])
            print("Rerank Score:", match["rerank_score"])

        print("-" * 50)

    # --------------------------------------------------
    # STEP 7: CONTEXT DISTILLATION
    # --------------------------------------------------

    print("\n========== CONTEXT DISTILLATION ==========\n")

    reranked_documents = [
        item["document"]
        for item in final_results
    ]

    sub_queries = [
        match["sub_query"]
        for item in multi_query_results
        for match in item["retrieval_matches"]
    ]

    # Remove duplicate sub-queries while preserving order
    sub_queries = list(dict.fromkeys(sub_queries))

    distilled_docs = distill_context(
        query=query,
        documents=reranked_documents,
        sub_queries=sub_queries,
        max_sentences=3
    )

    if not distilled_docs:
        raise RuntimeError(
            "Context distillation returned no documents."
        )

    for doc in distilled_docs:

        print(doc.page_content)
        print("Metadata:", doc.metadata)
        print("-" * 50)

    # --------------------------------------------------
    # STEP 8: CITATION GENERATION
    # --------------------------------------------------

    print("\n========== CITATION ENGINE ==========\n")

    citation_result = generate_citations(distilled_docs)

    print("Cited Context:\n")
    print(citation_result["context"])

    print("\nReferences:\n")

    for citation_id, source in citation_result["references"].items():

        print(f"[{citation_id}] {source}")

    # --------------------------------------------------
    # STEP 9: PIPELINE SUMMARY
    # --------------------------------------------------

    print("\n========== PIPELINE SUMMARY ==========\n")

    print("Documents loaded:", len(documents))
    print("Chunks created:", len(chunks))
    print("Multi-query results:", len(multi_query_results))
    print("Reranked results:", len(final_results))
    print("Distilled documents:", len(distilled_docs))
    print(
        "Citations generated:",
        len(citation_result["references"])
    )

    print(
        "\nRELIEFWEAVE END-TO-END TEST COMPLETED SUCCESSFULLY!"
    )


if __name__ == "__main__":
    main()
