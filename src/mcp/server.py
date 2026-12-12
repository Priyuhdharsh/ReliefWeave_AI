
from mcp.server import MCPServer

from src.core.config import load_config

from src.schemas.mcp_schema import KnowledgeSearchResult

from src.tools.mcp_knowledge_tools import (
    search_reliefweave_knowledge,
)

from src.mcp.resources.knowledge_resources import (
    register_knowledge_resources,
)

from src.mcp.prompts.emergency_prompts import (
    emergency_response_prompt,
    evidence_analysis_prompt,
)


# --------------------------------------------------
# 1. Load Configuration
# --------------------------------------------------

config = load_config()


# --------------------------------------------------
# 2. Initialize MCP Server
# --------------------------------------------------

mcp = MCPServer(
    name=config.mcp.server_name,
    instructions=(
        "ReliefWeave AI MCP server. "
        "Provides emergency knowledge search using "
        "FAISS, BM25 hybrid retrieval and Cross-Encoder reranking. "
        "Also provides knowledge resources and emergency prompts."
    ),
)


# --------------------------------------------------
# 3. Register MCP Tool
# --------------------------------------------------

@mcp.tool()
def search_emergency_knowledge(
    query: str,
    top_k: int = 5,
) -> KnowledgeSearchResult:
    """
    Search ReliefWeave emergency knowledge.

    Uses hybrid retrieval followed by Cross-Encoder reranking.
    Returns structured evidence with source information.
    """

    if not query or len(query.strip()) < 3:
        raise ValueError(
            "Query must contain at least 3 characters."
        )

    if not 1 <= top_k <= config.mcp.max_top_k:
        raise ValueError(
            f"top_k must be between 1 and "
            f"{config.mcp.max_top_k}."
        )

    return search_reliefweave_knowledge(
        query=query,
        top_k=top_k,
    )


# --------------------------------------------------
# 4. Register MCP Resources
# --------------------------------------------------

register_knowledge_resources(mcp)


# --------------------------------------------------
# 5. Register MCP Prompts
# --------------------------------------------------

@mcp.prompt()
def emergency_response(
    emergency_type: str,
    location: str,
    situation: str,
) -> str:
    """
    Generate structured guidance for an emergency situation.
    """

    return emergency_response_prompt(
        emergency_type=emergency_type,
        location=location,
        situation=situation,
    )


@mcp.prompt()
def analyze_emergency_evidence(
    query: str,
    evidence: str,
) -> str:
    """
    Analyze retrieved evidence for an emergency-related question.
    """

    return evidence_analysis_prompt(
        query=query,
        evidence=evidence,
    )


# --------------------------------------------------
# 6. Start MCP Server
# --------------------------------------------------

if __name__ == "__main__":
    mcp.run(
        transport=config.mcp.transport
    )
