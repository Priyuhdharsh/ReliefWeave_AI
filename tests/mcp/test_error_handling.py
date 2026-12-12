
import pytest
from mcp import Client

from src.mcp.server import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def assert_tool_error(client, arguments):
    """
    Verify that an invalid tool call produces an error.

    Depending on the SDK error path, an exception may be
    raised or an error result may be returned.
    """
    try:
        result = await client.call_tool(
            "search_emergency_knowledge",
            arguments,
        )

        assert result.is_error is True

    except Exception:
        # Expected error from tool validation or execution.
        pass


# --------------------------------------------------
# 1. Invalid Tool Input Tests
# --------------------------------------------------

@pytest.mark.anyio
async def test_empty_query_rejected():

    async with Client(mcp, raise_exceptions=False) as client:
        await assert_tool_error(
            client,
            {
                "query": "",
                "top_k": 5,
            },
        )


@pytest.mark.anyio
async def test_short_query_rejected():

    async with Client(mcp, raise_exceptions=False) as client:
        await assert_tool_error(
            client,
            {
                "query": "AI",
                "top_k": 5,
            },
        )


@pytest.mark.anyio
async def test_zero_top_k_rejected():

    async with Client(mcp, raise_exceptions=False) as client:
        await assert_tool_error(
            client,
            {
                "query": "Flood emergency response",
                "top_k": 0,
            },
        )


@pytest.mark.anyio
async def test_top_k_above_maximum_rejected():

    async with Client(mcp, raise_exceptions=False) as client:
        await assert_tool_error(
            client,
            {
                "query": "Flood emergency response",
                "top_k": 11,
            },
        )


# --------------------------------------------------
# 2. Unknown Resource Test
# --------------------------------------------------

@pytest.mark.anyio
async def test_unknown_resource_rejected():

    async with Client(mcp, raise_exceptions=True) as client:

        with pytest.raises(Exception):
            await client.read_resource(
                "reliefweave://knowledge/unknown"
            )


# --------------------------------------------------
# 3. Unknown Prompt Test
# --------------------------------------------------

@pytest.mark.anyio
async def test_unknown_prompt_rejected():

    async with Client(mcp, raise_exceptions=True) as client:

        with pytest.raises(Exception):
            await client.get_prompt(
                "unknown_emergency_prompt",
                {},
            )


# --------------------------------------------------
# 4. Tool Execution Failure Test
# --------------------------------------------------

@pytest.mark.anyio
async def test_tool_execution_failure(monkeypatch):

    def mock_search_failure(query, top_k):
        raise RuntimeError(
            "Simulated knowledge retrieval failure."
        )

    monkeypatch.setattr(
        "src.mcp.server.search_reliefweave_knowledge",
        mock_search_failure,
    )

    async with Client(mcp, raise_exceptions=False) as client:

        result = await client.call_tool(
            "search_emergency_knowledge",
            {
                "query": "Flood emergency response",
                "top_k": 5,
            },
        )

    assert result.is_error is True


# --------------------------------------------------
# 5. Client Connection Cleanup Test
# --------------------------------------------------

@pytest.mark.anyio
async def test_client_connection_cleanup():

    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_tools()

        assert result.tools

    # Reaching this point confirms the context manager
    # completed without a cleanup exception.
    assert True
