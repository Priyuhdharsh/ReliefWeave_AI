
import json

import pytest
from mcp import Client
from mcp.types import TextResourceContents

from src.mcp.server import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_list_knowledge_resources():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_resources()

    resource_uris = {
        str(resource.uri)
        for resource in result.resources
    }

    assert "reliefweave://knowledge/catalog" in resource_uris
    assert "reliefweave://knowledge/search-guide" in resource_uris


@pytest.mark.anyio
async def test_read_knowledge_catalog():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.read_resource(
            "reliefweave://knowledge/catalog"
        )

    assert result.contents

    content = result.contents[0]
    assert isinstance(content, TextResourceContents)

    catalog = json.loads(content.text)

    assert catalog["name"] == "ReliefWeave AI Knowledge Base"
    assert "FAISS semantic retrieval" in catalog["retrieval_methods"]
    assert "BM25 sparse retrieval" in catalog["retrieval_methods"]


@pytest.mark.anyio
async def test_read_knowledge_search_guide():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.read_resource(
            "reliefweave://knowledge/search-guide"
        )

    assert result.contents

    content = result.contents[0]
    assert isinstance(content, TextResourceContents)

    assert "ReliefWeave AI Knowledge Search Guide" in content.text
    assert "search_emergency_knowledge" in content.text
    assert "Cross-Encoder" in content.text
