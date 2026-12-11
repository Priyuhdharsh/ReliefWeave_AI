from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from src.core.config import load_config

# LLM
from src.models.llm import get_llm

# Self-RAG relevance evaluation (ISREL)
from src.retrieval.self_rag import (
    should_retrieve,
    evaluate_retrieved_documents
)
from src.evaluation.support_evaluator import evaluate_support
from src.evaluation.usefulness_evaluator import evaluate_usefulness
from src.evaluation.confidence_evaluator import evaluate_confidence

from src.schemas.self_rag_schema import RelevanceEvaluation

# Ingestion
from src.ingestion.loader import load_txt
from src.ingestion.splitter import split_documents

# Query processing
from src.retrieval.query_classifier import classify_query
from src.retrieval.query_decomposer import decompose_query
from src.retrieval.query_rewriter import rewrite_query
from src.retrieval.query_priority import classify_query_priority

# Retrieval
from src.retrieval.vector_store import create_vector_store
from src.retrieval.bm25_retriever import create_bm25_index
from src.retrieval.hybrid_retriever import hybrid_search
from src.retrieval.retrieval_evaluator import (
    evaluate_retrieval_coverage,
    load_ground_truth,
    evaluate_query_against_ground_truth
)
from src.retrieval.reranker import load_reranker, rerank_documents

# Context processing
from src.retrieval.context_distiller import distill_context
from src.retrieval.citation import generate_citations

# CRAG
from src.retrieval.crag_evaluator import (
    evaluate_retrieval_quality
)
from src.schemas.crag_schema import CRAGEvaluation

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
    requires_retrieval: bool
    query_type: str
    sub_queries: list
    essential_sub_queries: list[int]
    supplementary_sub_queries: list[int]
    documents: list
    coverage_report: dict
    relevance: str
    relevance_evaluation: RelevanceEvaluation | None
    support_evaluation: object | None
    usefulness_evaluation: object | None
    confidence_evaluation: dict | None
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
    ground_truth_query_id: str | None
    ground_truth_metrics: dict
    benchmark_mode: bool
    benchmark_top_k: int
    reranked_documents: list

# ==========================================
# SELF-RAG RETRIEVAL DECISION
# ==========================================

def retrieval_decision_node(state: AgenticState):
    """Decide whether retrieval is required."""
    query = state["query"]

    print("\\n========== SELF-RAG RETRIEVAL DECISION ==========")
    print("Query:", query)

    # Benchmark mode forces retrieval so retrieval metrics are not affected
    # by Self-RAG deciding to answer directly without searching the corpus.
    if state.get("benchmark_mode", False):
        requires_retrieval = True
        print("Benchmark mode: retrieval forced.")
    else:
        llm = get_llm()
        requires_retrieval = should_retrieve(
            query=query,
            llm=llm
        )

    print("Requires retrieval:", requires_retrieval)
    return {"requires_retrieval": requires_retrieval}


def route_after_retrieval_decision(state: AgenticState):
    if state["requires_retrieval"]:
        return "retrieve"
    return "direct_answer"


def direct_answer_node(state: AgenticState):
    """Answer directly when the query does not require knowledge-base retrieval."""
    llm = get_llm()
    prompt = (
        "Answer the user's question directly using general knowledge. "
        "Do not claim that you consulted the ReliefWeave knowledge base.\\n\\n"
        f"Question: {state['query']}"
    )
    response = llm.invoke(prompt)
    answer = response.content if hasattr(response, "content") else str(response)

    print("\\n========== DIRECT ANSWER (NO RETRIEVAL) ==========")
    print(answer)

    return {
        "answer": answer,
        "evidence_status": "not_required"
    }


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

    print("\\n========== QUERY DECOMPOSITION ==========")

    if query_type == "multi_part":
        sub_queries = decompose_query(query)
        if not sub_queries:
            sub_queries = [query]
    else:
        sub_queries = [query]

    print("Total sub-queries:", len(sub_queries))
    for index, sub_query in enumerate(sub_queries, start=1):
        print(f"{index}. {sub_query}")

    # Classify sub-queries according to the original user's intent.
    priority_result = classify_query_priority(
        original_query=query,
        sub_queries=sub_queries
    )

    essential_sub_queries = priority_result["essential_sub_queries"]
    supplementary_sub_queries = priority_result["supplementary_sub_queries"]

    print("\\n========== QUERY PRIORITY CLASSIFICATION ==========")
    print("Essential sub-query indexes:", essential_sub_queries)
    print("Supplementary sub-query indexes:", supplementary_sub_queries)

    return {
        "sub_queries": sub_queries,
        "essential_sub_queries": essential_sub_queries,
        "supplementary_sub_queries": supplementary_sub_queries
    }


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
    benchmark_mode = state.get("benchmark_mode", False)

    # Keep normal application behavior at Top 3. Use the configured K only
    # during offline benchmark runs.
    top_k = (
        state.get("benchmark_top_k", 5)
        if benchmark_mode
        else 3
    )

    print("\n========== RERANKING ==========")
    print("Reranking Top K:", top_k)

    reranked_results = rerank_documents(
        model=reranker,
        query=query,
        documents=documents,
        top_k=top_k
    )

    print("\n========== RERANKED DOCUMENT CONTENT ==========")

    for index, item in enumerate(reranked_results, start=1):
        print(f"\nDocument {index}")
        print("Score:", item["rerank_score"])
        print("Content:", item["document"].page_content)

    reranked_documents = [
        item["document"] for item in reranked_results
    ]

    print("\nReranked documents:", len(reranked_documents))

    # Preserve the first-pass ranked list before CRAG and ISREL can modify it.
    return {
        "documents": reranked_documents,
        "reranked_documents": reranked_documents
    }


# ==========================================
# GROUND-TRUTH RETRIEVAL EVALUATION
# ==========================================

def evaluate_ground_truth_node(state: AgenticState):
    """Evaluate initial reranked results against manually graded labels."""

    print("\n========== GROUND-TRUTH EVALUATION ==========")

    query_id = state.get("ground_truth_query_id")

    if not query_id:
        print("Ground-truth evaluation skipped: no query ID provided.")
        return {"ground_truth_metrics": {"status": "skipped", "reason": "No query ID provided."}}

    project_root = Path(__file__).resolve().parents[2]
    ground_truth_path = project_root / "ground_truth.json"
    ground_truth = load_ground_truth(ground_truth_path)

    if query_id not in ground_truth:
        raise KeyError(f"Ground-truth query ID not found: {query_id}")

    expected_query = ground_truth[query_id]["query"]
    actual_query = state["query"]

    if actual_query.strip().lower() != expected_query.strip().lower():
        print("Ground-truth evaluation skipped: query mismatch.")
        print("Expected:", expected_query)
        print("Actual:", actual_query)
        return {
            "ground_truth_metrics": {
                "status": "skipped",
                "reason": "Query does not match ground-truth query.",
                "query_id": query_id
            }
        }

    metrics = evaluate_query_against_ground_truth(
        retrieved_documents=state.get("reranked_documents") or state["documents"],
        query_id=query_id,
        ground_truth=ground_truth,
        k=5,
        relevance_threshold=1
    )

    print("Query ID:", metrics["query_id"])
    print("Precision@5:", round(metrics["precision_at_k"], 4))
    print("Recall@5:", round(metrics["recall_at_k"], 4))
    print("MRR:", round(metrics["mrr"], 4))
    print("nDCG@5:", round(metrics["ndcg_at_k"], 4))

    return {"ground_truth_metrics": metrics}


# ==========================================
# CRAG EVALUATION NODE
# ==========================================

def crag_evaluation_node(state: AgenticState):

    print("\n========== CRAG EVALUATION ==========")

    evaluation = evaluate_retrieval_quality(
        query=state["query"],
        sub_queries=state["sub_queries"],
        documents=state["documents"],
        essential_sub_queries=state["essential_sub_queries"]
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
        missing_queries=missing_queries,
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
# DOCUMENT GRADING NODE - SELF-RAG ISREL
# ==========================================

def grade_documents(state: AgenticState):
    """
    Evaluate retrieved documents with the Self-RAG-inspired ISREL evaluator.

    Relevant and partially relevant documents are retained.
    The complete structured evaluation is stored in graph state.
    """

    documents = state["documents"]
    query = state["query"]

    print("\n========== SELF-RAG ISREL EVALUATION ==========")

    if not documents:
        print("No documents available for relevance evaluation.")
        return {
            "documents": [],
            "relevance": "no",
            "relevance_evaluation": None
        }

    llm = get_llm()

    result = evaluate_retrieved_documents(
        query=query,
        documents=documents,
        llm=llm
    )

    relevant_documents = result["relevant_documents"]
    evaluation = result["relevance_evaluation"]

    relevance = "yes" if relevant_documents else "no"

    print("Original documents:", len(documents))
    print("Relevant documents:", len(relevant_documents))
    print("Relevance:", relevance)

    if evaluation is not None:
        for assessment in evaluation.assessments:
            print(
                f"\nDocument {assessment.document_id}: "
                f"{assessment.relevance}"
            )
            print("Reason:", assessment.reason)

    return {
        "documents": relevant_documents,
        "relevance": relevance,
        "relevance_evaluation": evaluation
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
# ANSWER GENERATION NODE
# ==========================================

def generate_answer_node(state: AgenticState):
    """Generate an answer grounded only in the distilled retrieved evidence."""
    query = state["query"]
    documents = state["documents"]

    if not documents:
        return {"answer": "I could not find relevant supporting information in the ReliefWeave knowledge base."}

    context = "\\n\\n".join(doc.page_content for doc in documents)

    prompt = f"""
You are the ReliefWeave AI assistant.

Answer the user's question using ONLY the evidence in the context below.
Do not invent locations, organizations, eligibility rules, or procedures.
If a requested detail is absent, clearly say it is not specified.

USER QUESTION:
{query}

RETRIEVED CONTEXT:
{context}

Write a clear, concise answer and distinguish known information from missing information.
"""
    llm = get_llm()
    response = llm.invoke(prompt)
    answer = response.content if hasattr(response, "content") else str(response)

    print("\\n========== ANSWER GENERATION ==========")
    print(answer)
    return {"answer": answer}


# ==========================================
# SELF-RAG ISSUP - SUPPORT EVALUATION
# ==========================================

def evaluate_support_node(state: AgenticState):
    print("\\n========== SELF-RAG ISSUP SUPPORT EVALUATION ==========")

    evaluation = evaluate_support(
        query=state["query"],
        answer=state["answer"],
        documents=state["documents"],
        llm=get_llm()
    )

    print("Support status:", evaluation.support_status)
    print("Reason:", evaluation.reason)
    print("Unsupported claims:", evaluation.unsupported_claims)
    return {"support_evaluation": evaluation}


# ==========================================
# SELF-RAG ISUSE - USEFULNESS EVALUATION
# ==========================================

def evaluate_usefulness_node(state: AgenticState):
    print("\\n========== SELF-RAG ISUSE USEFULNESS EVALUATION ==========")

    evaluation = evaluate_usefulness(
        query=state["query"],
        answer=state["answer"],
        llm=get_llm()
    )

    print("Usefulness:", evaluation.usefulness)
    print("Reason:", evaluation.reason)
    print("Missing information:", evaluation.missing_information)
    return {"usefulness_evaluation": evaluation}


# ==========================================
# CONFIDENCE EVALUATION NODE
# ==========================================

def confidence_evaluation_node(state: AgenticState):
    print("\\n========== CONFIDENCE EVALUATION ==========")

    evaluation = evaluate_confidence(
        relevance_evaluation=state.get("relevance_evaluation"),
        crag_evaluation=state.get("crag_evaluation"),
        support_evaluation=state.get("support_evaluation"),
        usefulness_evaluation=state.get("usefulness_evaluation")
    )

    print("Confidence:", evaluation["confidence"])
    print("Decision:", evaluation["decision"])
    for reason in evaluation["reasons"]:
        print("Reason:", reason)

    return {"confidence_evaluation": evaluation}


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

    workflow.add_node("retrieval_decision", retrieval_decision_node)
    workflow.add_node("direct_answer", direct_answer_node)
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
    workflow.add_node("ground_truth_evaluation", evaluate_ground_truth_node)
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
    workflow.add_node("generate_answer", generate_answer_node)
    workflow.add_node("evaluate_support", evaluate_support_node)
    workflow.add_node("evaluate_usefulness", evaluate_usefulness_node)
    workflow.add_node("confidence_evaluate", confidence_evaluation_node)
    workflow.add_node("citation", citation_node)

    workflow.add_edge(START, "retrieval_decision")
    workflow.add_conditional_edges(
        "retrieval_decision",
        route_after_retrieval_decision,
        {
            "retrieve": "classify",
            "direct_answer": "direct_answer"
        }
    )
    workflow.add_edge("direct_answer", END)
    workflow.add_edge("classify", "query_router")
    workflow.add_edge("query_router", "decompose")
    workflow.add_edge("decompose", "rewrite")
    workflow.add_edge("rewrite", "retrieve")
    workflow.add_edge("retrieve", "coverage")
    workflow.add_edge("coverage", "rerank")
    workflow.add_edge("rerank", "ground_truth_evaluation")
    workflow.add_edge("ground_truth_evaluation", "crag_evaluate")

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

    workflow.add_edge("distill", "generate_answer")
    workflow.add_edge("generate_answer", "evaluate_support")
    workflow.add_edge("evaluate_support", "evaluate_usefulness")
    workflow.add_edge("evaluate_usefulness", "confidence_evaluate")
    workflow.add_edge("confidence_evaluate", "citation")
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
        # Use an exact benchmark query when running ground-truth evaluation.
        "query": "Where can disaster-affected families get food assistance?",
        "ground_truth_query_id": "Q001",
        "ground_truth_metrics": {},
        "benchmark_mode": False,
        "benchmark_top_k": 3,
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
        "confidence_evaluation": None,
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
    print("Essential Subqueries:", result["essential_sub_queries"])
    print("Supplementary Subqueries:", result["supplementary_sub_queries"])
    print("\nRelevance:", result["relevance"])
    print("\nGenerated Answer:", result.get("answer", ""))

    print("\n========== RETRIEVAL METRICS ==========")
    metrics = result.get("ground_truth_metrics", {})
    if metrics and metrics.get("status") != "skipped":
        print("Query ID:", metrics.get("query_id"))
        print("Precision@K:", metrics.get("precision_at_k"))
        print("Recall@K:", metrics.get("recall_at_k"))
        print("MRR:", metrics.get("mrr"))
        print("nDCG@K:", metrics.get("ndcg_at_k"))
    else:
        print("Ground-truth evaluation was skipped:", metrics.get("reason", "No metrics returned."))

    support_result = result.get("support_evaluation")
    if support_result is not None:
        print("ISSUP:", support_result.support_status)

    usefulness_result = result.get("usefulness_evaluation")
    if usefulness_result is not None:
        print("ISUSE:", usefulness_result.usefulness)

    confidence_result = result.get("confidence_evaluation")
    if confidence_result is not None:
        print("\nConfidence:", confidence_result["confidence"])
        print("Confidence Decision:", confidence_result["decision"])
        print("Confidence Reasons:", confidence_result["reasons"])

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
