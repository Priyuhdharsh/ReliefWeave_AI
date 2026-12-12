
import pytest
from mcp import Client

from src.mcp.server import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_get_available_shelters():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.call_tool(
            "get_available_shelters",
            {"location": "Chennai"}
        )

    assert result.is_error is False
    assert result.structured_content is not None

    assert result.structured_content["location"] == "Chennai"
    assert result.structured_content["shelters"] == [
        "Shelter A",
        "Shelter B"
    ]
    assert result.structured_content["count"] == 2
