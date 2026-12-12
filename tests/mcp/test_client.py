
import pytest
from mcp import Client

from src.mcp.server import mcp
from src.schemas.mcp_schema import (
    EvidenceItem,
    KnowledgeSearchResult,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_client_discovers_knowledge_tool():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_tools()

    tool_names = {
        tool.name
        for tool in result.tools
    }

    assert "search_emergency_knowledge" in tool_names


@pytest.mark.anyio
async def test_client_calls_knowledge_tool(monkeypatch):

    def mock_search(query, top_k):
        return KnowledgeSearchResult(
            query=query,
            results=[
                EvidenceItem(
                    content="Move people to higher ground.",
                    source="flood_guidelines.pdf",
                    score=0.95,
                )
            ],
            result_count=1,
            message="Knowledge search completed successfully.",
        )

    monkeypatch.setattr(
        "src.mcp.server.search_reliefweave_knowledge",
        mock_search,
    )

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool(
            "search_emergency_knowledge",
            {
                "query": "Flood safety measures",
                "top_k": 5,
            },
        )

    assert result.is_error is False
    assert result.structured_content is not None

    response = result.structured_content

    assert response["query"] == "Flood safety measures"
    assert response["result_count"] == 1
    assert response["results"][0]["source"] == "flood_guidelines.pdf"
    assert "higher ground" in response["results"][0]["content"]


@pytest.mark.anyio
async def test_client_handles_empty_knowledge_results(monkeypatch):

    def mock_search(query, top_k):
        return KnowledgeSearchResult(
            query=query,
            results=[],
            result_count=0,
            message="No relevant evidence found.",
        )

    monkeypatch.setattr(
        "src.mcp.server.search_reliefweave_knowledge",
        mock_search,
    )

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool(
            "search_emergency_knowledge",
            {
                "query": "Unknown emergency topic",
                "top_k": 5,
            },
        )

    assert result.is_error is False
    assert result.structured_content["result_count"] == 0
