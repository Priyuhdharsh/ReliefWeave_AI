
from functools import lru_cache
from contextlib import redirect_stdout
from pathlib import Path
import logging
import sys

from src.schemas.mcp_schema import (
    EvidenceItem,
    KnowledgeSearchResult,
)
from src.retrieval.hybrid_retriever import hybrid_search
from src.retrieval.reranker import rerank_documents


# ---------------------------------------------------------
# MCP ERROR LOGGER
# ---------------------------------------------------------

logger = logging.getLogger("reliefweave.mcp")
logger.setLevel(logging.ERROR)
logger.propagate = False

if not logger.handlers:
    log_path = Path(__file__).resolve().parents[2] / "mcp_debug.log"

    handler = logging.FileHandler(
        log_path,
        encoding="utf-8",
    )

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)


# ---------------------------------------------------------
# KNOWLEDGE RESOURCE INITIALIZATION
# ---------------------------------------------------------

@lru_cache(maxsize=1)
def get_knowledge_resources():
    """
    Initialize retrieval resources once.

    Redirect Python stdout to stderr because MCP STDIO
    reserves stdout for JSON-RPC protocol messages.
    """

    from src.workflows.agentic_rag import initialize_resources

    try:
        with redirect_stdout(sys.stderr):
            return initialize_resources()

    except Exception:
        logger.exception(
            "MCP knowledge resource initialization failed"
        )
        raise


# ---------------------------------------------------------
# MCP KNOWLEDGE SEARCH
# ---------------------------------------------------------

def search_reliefweave_knowledge(
    query: str,
    top_k: int = 5,
) -> KnowledgeSearchResult:
    """
    Search ReliefWeave knowledge using:

    1. FAISS semantic retrieval
    2. BM25 sparse retrieval
    3. Hybrid retrieval
    4. Cross-Encoder reranking
    """

    try:
        query = query.strip()

        if len(query) < 3:
            raise ValueError(
                "Query must contain at least 3 characters."
            )

        if not 1 <= top_k <= 10:
            raise ValueError(
                "top_k must be between 1 and 10."
            )

        # Protect the complete retrieval pipeline.
        with redirect_stdout(sys.stderr):

            resources = get_knowledge_resources()

            vector_store = resources["vector_store"]
            bm25 = resources["bm25"]
            chunks = resources["chunks"]
            reranker = resources["reranker"]

            # Stage 1: Hybrid retrieval
            hybrid_results = hybrid_search(
                vector_store=vector_store,
                bm25=bm25,
                docs=chunks,
                query=query,
                k_semantic=top_k,
                k_sparse=top_k,
            )

            if not hybrid_results:
                return KnowledgeSearchResult(
                    query=query,
                    results=[],
                    result_count=0,
                    message="No relevant evidence found.",
                )

            # Extract LangChain Documents.
            candidate_documents = [
                item["document"]
                for item in hybrid_results
            ]

            # Stage 2: Cross-Encoder reranking
            reranked_results = rerank_documents(
                model=reranker,
                query=query,
                documents=candidate_documents,
                top_k=top_k,
            )

            evidence = []

            for item in reranked_results:
                document = item["document"]
                metadata = document.metadata or {}

                evidence.append(
                    EvidenceItem(
                        content=document.page_content,
                        source=str(
                            metadata.get("source", "Unknown")
                        ),
                        score=float(item["rerank_score"]),
                    )
                )

            return KnowledgeSearchResult(
                query=query,
                results=evidence,
                result_count=len(evidence),
                message="Knowledge search completed successfully.",
            )

    except Exception:
        logger.exception(
            "MCP knowledge search failed | query=%r | top_k=%s",
            query,
            top_k,
        )
        raise
