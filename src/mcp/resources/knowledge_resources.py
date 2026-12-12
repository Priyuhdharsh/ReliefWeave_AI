
from datetime import datetime, timezone


def get_knowledge_catalog() -> dict:
    """Return metadata about the ReliefWeave knowledge base."""

    return {
        "name": "ReliefWeave AI Knowledge Base",
        "description": (
            "Emergency response knowledge powered by "
            "hybrid retrieval and reranking."
        ),
        "retrieval_methods": [
            "FAISS semantic retrieval",
            "BM25 sparse retrieval",
            "Hybrid retrieval",
            "Cross-Encoder reranking",
        ],
        "available_tool": "search_emergency_knowledge",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def get_knowledge_search_guide() -> str:
    """Return instructions for searching ReliefWeave knowledge."""

    return """
# ReliefWeave AI Knowledge Search Guide

## Available tool
Use `search_emergency_knowledge` to search emergency-related topics.

## Search guidelines
1. Provide a clear question with at least 3 characters.
2. The `top_k` parameter accepts values from 1 to 10.
3. Retrieval uses FAISS semantic search and BM25 sparse search.
4. Hybrid retrieval combines the results.
5. A Cross-Encoder reranks the retrieved documents.
6. Review the returned evidence and its source before using it.
7. An empty result means no relevant evidence was retrieved.

## Example
What should emergency responders do during a flood?
"""


def register_knowledge_resources(mcp):
    """Register ReliefWeave resources on the existing MCP server."""

    @mcp.resource(
        "reliefweave://knowledge/catalog",
        name="knowledge_catalog",
        description="Metadata about the ReliefWeave knowledge base.",
        mime_type="application/json",
    )
    def knowledge_catalog() -> dict:
        return get_knowledge_catalog()

    @mcp.resource(
        "reliefweave://knowledge/search-guide",
        name="knowledge_search_guide",
        description="Instructions for searching ReliefWeave knowledge.",
        mime_type="text/markdown",
    )
    def knowledge_search_guide() -> str:
        return get_knowledge_search_guide()
