import json
import re
from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.core.config import load_config

# LLM
from src.models.llm import get_llm

# Ingestion
from src.ingestion.loader import load_txt
from src.ingestion.splitter import split_documents

# Query processing
from src.retrieval.query_classifier import classify_query
from src.retrieval.query_decomposer import decompose_query
from src.retrieval.query_rewriter import rewrite_query

# Retrieval
from src.retrieval.vector_store import create_vector_store
from src.retrieval.bm25_retriever import create_bm25_index
from src.retrieval.hybrid_retriever import hybrid_search
from src.retrieval.retrieval_evaluator import evaluate_retrieval_coverage
from src.retrieval.reranker import load_reranker, rerank_documents

# Context processing
from src.retrieval.context_distiller import distill_context
from src.retrieval.citation import generate_citations

# CRAG
from src.retrieval.crag_evaluator import (
    evaluate_retrieval_quality
)
from src.retrieval.crag_schema import CRAGEvaluation

from src.workflows.crag_router import (
    route_crag_decision,
    get_missing_sub_queries,
    retrieve_missing_evidence,
    rerank_missing_evidence
)


# ==========================================
# AGENTIC STATE
# ==========================================

class AgenticState(TypedDict):
    query: str
    query_type: str
    sub_queries: list
    documents: list
    coverage_report: dict
    relevance: str
    answer: str
    citation_context: str
    references: dict
    retry_count: int
    route: str
    crag_evaluation: CRAGEvaluation
    previous_supported_sub_queries: list[int]
    new_document_count: int
    evidence_status: str
    fallback_reason: str

# ==========================================
# QUERY CLASSIFIER NODE
# ==========================================


def classify_query_node(state: AgenticState):
    query = state["query"]
    category = classify_query(query)

    print("\n========== QUERY CLASSIFICATION ==========")
    print("Query:", query)
    print("Category:", category)

    return {"query_type": category}


# ==========================================
# QUERY ROUTER NODE
# ==========================================

def query_router(state: AgenticState):
    query = state["query"].lower()

    if "food" in query:
        route = "food"
    elif "medical" in query:
        route = "medical"
    elif "shelter" in query:
        route = "shelter"
    else:
        route = "general"

    print("\n========== QUERY ROUTING ==========")
    print("Route:", route)

    return {"route": route}


# ==========================================
# QUERY DECOMPOSER NODE
# ==========================================

def decompose_query_node(state: AgenticState):
    query = state["query"]
    query_type = state["query_type"]

    print("\n========== QUERY DECOMPOSITION ==========")

    if query_type == "multi_part":
        sub_queries = decompose_query(query)
        if not sub_queries:
            sub_queries = [query]
    else:
        sub_queries = [query]

    print("Total sub-queries:", len(sub_queries))
    for index, sub_query in enumerate(sub_queries, start=1):
        print(f"{index}. {sub_query}")

    return {"sub_queries": sub_queries}


# ==========================================
# QUERY REWRITER NODE
# ==========================================

def rewrite_query_node(state: AgenticState):
    sub_queries = state["sub_queries"]
    rewritten_queries = []

    for query in sub_queries:
        rewritten_queries.append(rewrite_query(query))

    print("\n========== QUERY REWRITING ==========")
    for query in rewritten_queries:
        print("-", query)

    return {"sub_queries": rewritten_queries}


# ==========================================
# INITIALIZE RESOURCES
# ==========================================

def initialize_resources():
    project_root = Path(__file__).resolve().parents[2]
    data_path = project_root / "data" / "documents"
    files = sorted(data_path.glob("*.txt"))

    if not files:
        raise FileNotFoundError(
            f"No TXT documents found in {data_path}"
        )

    documents = []
    for file in files:
        documents.append(load_txt(str(file)))

    print("\nDocuments loaded:", len(documents))

    chunks = split_documents(documents)
    print("Chunks created:", len(chunks))

    vector_store = create_vector_store(chunks)
    print("FAISS vector store created.")

    bm25 = create_bm25_index(chunks)
    print("BM25 index created.")

    reranker = load_reranker()
    print("Reranker loaded.")

    return {
        "documents": documents,
        "chunks": chunks,
        "vector_store": vector_store,
        "bm25": bm25,
        "reranker": reranker
    }


# ==========================================
# MULTI-QUERY HYBRID RETRIEVAL NODE
# ==========================================

def retrieve_documents(state: AgenticState, vector_store, bm25, docs):
    sub_queries = state["sub_queries"]
    all_documents = {}

    print("\n========== HYBRID RETRIEVAL ==========")

    for query in sub_queries:
        print("\nRetrieving for:", query)

        # Adaptive retrieval based on query length
        query_length = len(query.split())
        if query_length > 8:
            k_semantic = 8
            k_sparse = 8
        else:
            k_semantic = 3
            k_sparse = 3

        print("Semantic K:", k_semantic)
        print("Sparse K:", k_sparse)

        hybrid_results = hybrid_search(
            vector_store=vector_store,
            bm25=bm25,
            docs=docs,
            query=query,
            k_semantic=k_semantic,
            k_sparse=k_sparse
        )

        print("Retrieved candidates:", len(hybrid_results))

        # Deduplicate by document content
        for item in hybrid_results:
            document = item["document"]
            content = document.page_content
            if content not in all_documents:
                all_documents[content] = document

    unique_documents = list(all_documents.values())
    print("\nTotal unique retrieved documents:", len(unique_documents))

    return {"documents": unique_documents}


# ==========================================
# RETRIEVAL COVERAGE EVALUATION NODE
# ==========================================

def evaluate_coverage_node(state: AgenticState):
    sub_queries = state["sub_queries"]
    documents = state["documents"]

    print("\n========== RETRIEVAL COVERAGE NODE ==========")

    coverage_report = evaluate_retrieval_coverage(
        sub_queries=sub_queries,
        documents=documents
    )

    return {"coverage_report": coverage_report}


# ==========================================
# RERANKING NODE
# ==========================================

def rerank_documents_node(state: AgenticState, reranker):
    query = state["query"]
    documents = state["documents"]

    print("\n========== RERANKING ==========")

    reranked_results = rerank_documents(
        model=reranker,
        query=query,
        documents=documents,
        top_k=3
    )

    reranked_documents = [
        item["document"] for item in reranked_results
    ]

    print("Reranked documents:", len(reranked_documents))
    return {"documents": reranked_documents}


# ==========================================
# CRAG EVALUATION NODE
# ==========================================

def crag_evaluation_node(state: AgenticState):

    print("\n========== CRAG EVALUATION ==========")

    evaluation = evaluate_retrieval_quality(
        query=state["query"],
        sub_queries=state["sub_queries"],
        documents=state["documents"]
    )

    print("Decision:", evaluation.decision)
    print("Reason:", evaluation.reason)
    print("Supported:", evaluation.supported_sub_queries)
    print("Missing:", evaluation.missing_sub_queries)

    return {
        "crag_evaluation": evaluation,
        "evidence_status": "sufficient" if evaluation.decision == "correct" else "needs_correction"
    }

# ==========================================
# CRAG CONDITIONAL ROUTING
# ==========================================



def route_after_crag(state: AgenticState):
    """Choose whether to use evidence, retry retrieval, or stop safely."""

    evaluation = state["crag_evaluation"]
    config = load_config().crag

    print("\n========== CRAG ROUTING ==========")
    print("CRAG decision:", evaluation.decision)
    print("Retry count:", state["retry_count"], "/", config.max_retries)

    # 1. Evidence is sufficient
    if evaluation.decision == "correct":
        print("Evidence status: sufficient")
        return "use_evidence"

    # 2. Calculate evidence coverage progress
    previous = set(
        state.get("previous_supported_sub_queries", [])
    )

    current = set(evaluation.supported_sub_queries)

    newly_supported = current - previous

    print("Newly supported subqueries:", sorted(newly_supported))

    # 3. Check maximum corrective retrieval attempts
    if state["retry_count"] >= config.max_retries:
        print("Stopping: maximum corrective retrieval attempts reached.")
        return "fallback"

    # 4. Check whether retrieval made progress
    if config.stop_if_no_new_evidence and state["retry_count"] > 0:

        if state["new_document_count"] == 0 and not newly_supported:
            print(
                "Stopping: no new documents and "
                "no evidence coverage progress."
            )
            return "fallback"

    # 5. Log evidence progress
    if newly_supported:
        print(
            "Evidence progress detected:",
            sorted(newly_supported)
        )
    else:
        print("No new subqueries became supported.")

    # 6. Corrective retrieval is required
    print("Selected route: corrective_retrieval")

    return "corrective_retrieval"



def corrective_retrieval_node(
    state: AgenticState,
    vector_store,
    bm25,
    chunks,
    reranker
):
    print("\n========== CRAG CORRECTIVE RETRIEVAL ==========")

    evaluation = state["crag_evaluation"]
    missing_queries = get_missing_sub_queries(
        evaluation=evaluation,
        sub_queries=state["sub_queries"]
    )

    if not missing_queries:
        print("No missing subqueries found.")
        return {"new_document_count": 0}

    print("Missing queries:", missing_queries)

    retrieved_results = retrieve_missing_evidence(
        vector_store=vector_store,
        bm25=bm25,
        docs=chunks,
        missing_queries=missing_queries
    )

    reranked_results = rerank_missing_evidence(
        reranker=reranker,
        query=state["query"],
        retrieved_results=retrieved_results,
        top_k=3
    )

    corrective_documents = [item["document"] for item in reranked_results]
    existing_documents = state["documents"]
    existing_content = {doc.page_content for doc in existing_documents}
    new_documents = [
        doc for doc in corrective_documents
        if doc.page_content not in existing_content
    ]

    combined_documents = {
        doc.page_content: doc for doc in existing_documents
    }
    for doc in corrective_documents:
        combined_documents[doc.page_content] = doc

    final_documents = list(combined_documents.values())
    retry_count = state["retry_count"] + 1

    print("Corrective candidates:", len(corrective_documents))
    print("New unique documents:", len(new_documents))
    print("Previous supported subqueries:", evaluation.supported_sub_queries)
    print("Retry count:", retry_count)
    print("Total combined documents:", len(final_documents))

    return {
        "documents": final_documents,
        "previous_supported_sub_queries": evaluation.supported_sub_queries,
        "new_document_count": len(new_documents),
        "retry_count": retry_count
    }


def insufficient_evidence_node(state: AgenticState):
    """Record a safe fallback instead of presenting incomplete evidence as complete."""
    evaluation = state.get("crag_evaluation")
    reason = (
        evaluation.reason
        if evaluation is not None
        else "CRAG evaluation was not available."
    )
    missing = (
        evaluation.missing_sub_queries
        if evaluation is not None
        else []
    )
    fallback_reason = (
        f"Evidence remained insufficient after {state['retry_count']} "
        f"corrective retrieval attempt(s). Missing subquery indices: {missing}. "
        f"Last CRAG assessment: {reason}"
    )

    print("\n========== INSUFFICIENT EVIDENCE FALLBACK ==========")
    print(fallback_reason)

    return {
        "evidence_status": "insufficient",
        "fallback_reason": fallback_reason,
        "relevance": "no",
        "answer": (
            "I could not find sufficient supporting information to answer "
            "all parts of this question reliably. Please consult the cited "
            "relief authority or provide additional trusted documents."
        )
    }


# ==========================================
# DOCUMENT GRADING NODE - LLM BASED
# ==========================================

def grade_documents(state: AgenticState):
    documents = state["documents"]
    sub_queries = state["sub_queries"]

    if not documents:
        print("\n========== LLM DOCUMENT GRADING ==========")
        print("No documents available for grading.")
        return {"documents": [], "relevance": "no"}

    # Initialize the configured LLM.
    llm = get_llm()

    # Give each document a stable ID for this grading request.
    document_text = "\n\n".join(
        f"DOCUMENT {index}:\n{doc.page_content}"
        for index, doc in enumerate(documents)
    )

    query_text = "\n".join(
        f"{index}. {query}"
        for index, query in enumerate(sub_queries)
    )

    prompt = f"""
You are a document relevance evaluator for a Retrieval-Augmented Generation system.

Determine whether each document contains explicit, useful evidence that answers
at least one of the sub-queries. Evaluate meaning and evidence, not keyword overlap.

SUB-QUERIES:
{query_text}

DOCUMENTS:
{document_text}

RULES:
1. Evaluate every supplied document exactly once.
2. A document is relevant only when its content provides useful evidence for
   answering at least one sub-query.
3. Shared words or a shared general topic are not sufficient evidence.
4. Do not infer facts that are not stated in the document.
5. matched_sub_queries must contain only valid zero-based sub-query indices.
6. If relevant is false, matched_sub_queries must be an empty list.
7. Return valid JSON only. Do not use Markdown fences or add commentary.

Return this exact JSON structure:
{{
  "results": [
    {{
      "document_id": 0,
      "relevant": true,
      "matched_sub_queries": [0, 2],
      "reason": "Brief explanation based on the document evidence."
    }}
  ]
}}
"""

    response = llm.invoke(prompt)
    response_text = response.content.strip()

    # Remove optional Markdown fences if the model returns them.
    response_text = re.sub(r"^```(?:json)?\s*", "", response_text)
    response_text = re.sub(r"\s*```$", "", response_text)

    # Parse the JSON object, allowing harmless text around it.
    try:
        json_start = response_text.find("{")
        json_end = response_text.rfind("}")
        if json_start == -1 or json_end == -1 or json_end < json_start:
            raise ValueError("No JSON object found in the LLM response.")

        grading_result = json.loads(response_text[json_start:json_end + 1])
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(
            "Document grader returned invalid JSON. "
            f"Raw response: {response_text}"
        ) from exc

    results = grading_result.get("results")
    if not isinstance(results, list):
        raise ValueError("Document grader JSON must contain a results list.")

    relevant_documents = []
    seen_document_ids = set()

    print("\n========== LLM DOCUMENT GRADING ==========")

    for result in results:
        if not isinstance(result, dict):
            continue

        document_id = result.get("document_id")
        is_relevant = result.get("relevant")
        matched_sub_queries = result.get("matched_sub_queries", [])
        reason = result.get("reason", "No reason provided.")

        if not isinstance(document_id, int):
            continue
        if document_id < 0 or document_id >= len(documents):
            continue
        if document_id in seen_document_ids:
            continue

        seen_document_ids.add(document_id)

        # Accept only explicit boolean true from the model.
        if is_relevant is True:
            relevant_documents.append(documents[document_id])

        print("\nDocument:", document_id)
        print("Relevant:", is_relevant is True)
        print("Matched sub-queries:", matched_sub_queries)
        print("Reason:", reason)

    relevance = "yes" if relevant_documents else "no"

    print("\nRelevant documents:", len(relevant_documents))
    print("Relevance:", relevance)

    return {
        "documents": relevant_documents,
        "relevance": relevance
    }


# ==========================================
# CONTEXT DISTILLATION NODE
# ==========================================

def distill_documents_node(state: AgenticState):
    query = state["query"]
    documents = state["documents"]
    sub_queries = state["sub_queries"]

    print("\n========== CONTEXT DISTILLATION ==========")

    distilled_docs = distill_context(
        query=query,
        documents=documents,
        sub_queries=sub_queries,
        max_sentences=3
    )

    print("Distillation completed.")
    return {"documents": distilled_docs}


# ==========================================
# CITATION NODE
# ==========================================

def citation_node(state: AgenticState):
    documents = state["documents"]

    print("\n========== CITATION GENERATION ==========")

    citation_result = generate_citations(documents)
    print("Citation generation completed.")

    return {
        "citation_context": citation_result["context"],
        "references": citation_result["references"]
    }


# ==========================================
# CONDITIONAL ROUTING AFTER GRADING
# ==========================================

def route_after_grading(state: AgenticState):
    if state["relevance"] == "yes":
        return "relevant"
    return "not_relevant"


# ==========================================
# BUILD AGENTIC RAG GRAPH
# ==========================================

def build_agentic_graph(resources):
    vector_store = resources["vector_store"]
    bm25 = resources["bm25"]
    chunks = resources["chunks"]
    reranker = resources["reranker"]

    workflow = StateGraph(AgenticState)

    workflow.add_node("classify", classify_query_node)
    workflow.add_node("query_router", query_router)
    workflow.add_node("decompose", decompose_query_node)
    workflow.add_node("rewrite", rewrite_query_node)

    workflow.add_node(
        "retrieve",
        lambda state: retrieve_documents(
            state, vector_store, bm25, chunks
        )
    )

    workflow.add_node("coverage", evaluate_coverage_node)

    workflow.add_node(
        "rerank",
        lambda state: rerank_documents_node(state, reranker)
    )
    workflow.add_node(
        "crag_evaluate",
        crag_evaluation_node
    )

    workflow.add_node(
        "corrective_retrieve",
        lambda state: corrective_retrieval_node(
            state,
            vector_store,
            bm25,
            chunks,
            reranker
        )
    )

    workflow.add_node("insufficient_evidence", insufficient_evidence_node)
    workflow.add_node("grade", grade_documents)
    workflow.add_node("distill", distill_documents_node)
    workflow.add_node("citation", citation_node)

    workflow.add_edge(START, "classify")
    workflow.add_edge("classify", "query_router")
    workflow.add_edge("query_router", "decompose")
    workflow.add_edge("decompose", "rewrite")
    workflow.add_edge("rewrite", "retrieve")
    workflow.add_edge("retrieve", "coverage")
    workflow.add_edge("coverage", "rerank")
    workflow.add_edge("rerank", "crag_evaluate")

    workflow.add_conditional_edges(
        "crag_evaluate",
        route_after_crag,
        {
            "use_evidence": "grade",
            "corrective_retrieval": "corrective_retrieve",
            "fallback": "insufficient_evidence"
        }
    )

    # Re-evaluate after every corrective retrieval attempt.
    workflow.add_edge("corrective_retrieve", "crag_evaluate")
    workflow.add_edge("insufficient_evidence", END)

    workflow.add_conditional_edges(
        "grade",
        route_after_grading,
        {
            "relevant": "distill",
            "not_relevant": END
        }
    )

    workflow.add_edge("distill", "citation")
    workflow.add_edge("citation", END)

    return workflow.compile()


# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    resources = initialize_resources()
    print("\nAll resources initialized successfully.")

    app = build_agentic_graph(resources)
    print("\nAgentic RAG graph created successfully.")

    initial_state = {
        # "query": "Where can people get food assistance?",
        "query": "What food assistance is available for disaster-affected families, and where can they collect it?",
        "query_type": "",
        "sub_queries": [],
        "documents": [],
        "coverage_report": {},
        "relevance": "",
        "answer": "",
        "citation_context": "",
        "references": {},
        "retry_count": 0,
        "route": "",
        "previous_supported_sub_queries": [],
        "new_document_count": 0,
        "evidence_status": "pending",
        "fallback_reason": ""
    }

    result = app.invoke(initial_state)

    print("\n========== AGENTIC RAG RESULTS ==========")
    print("\nQuery:", initial_state["query"])
    print("\nQuery Type:", result["query_type"])
    print("\nRoute:", result["route"])
    print("\nSub Queries:", result["sub_queries"])
    print("\nRelevance:", result["relevance"])
    print("\nEvidence Status:", result.get("evidence_status", "unknown"))
    print("Retry Count:", result.get("retry_count", 0))
    if result.get("fallback_reason"):
        print("Fallback Reason:", result["fallback_reason"])
    if result.get("answer"):
        print("Fallback/Answer:", result["answer"])

    print("\nCoverage Report:")
    for query, coverage in result.get("coverage_report", {}).items():
        print(
            f"- {query}: {coverage['status']} "
            f"({coverage['best_match_ratio'] * 100:.2f}%)"
        )

    print("\nCitation Context:")
    print(result.get("citation_context", ""))

    print("\nReferences:")
    print(result.get("references", {}))
    print("\n=========================================")


if __name__ == "__main__":
    main()
