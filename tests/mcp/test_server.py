
import pytest
from mcp import Client

from src.mcp.server import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_mcp_server_exposes_knowledge_search_tool():

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_tools()

    tool_names = {
        tool.name
        for tool in result.tools
    }

    assert "search_emergency_knowledge" in tool_names


@pytest.mark.anyio
async def test_mcp_server_exposes_expected_resources():

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_resources()

    resource_uris = {
        str(resource.uri)
        for resource in result.resources
    }

    assert "reliefweave://knowledge/catalog" in resource_uris
    assert "reliefweave://knowledge/search-guide" in resource_uris
