
from types import SimpleNamespace

import pytest

from src.workflows import supervisor_worker


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeMCPClient:
    """Mock MCP client for testing response parsing."""

    def __init__(self, response):
        self.response = response
        self.received_query = None
        self.received_top_k = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def search_knowledge(self, query, top_k):
        self.received_query = query
        self.received_top_k = top_k
        return self.response


def mock_mcp_client(monkeypatch, response):
    fake_client = FakeMCPClient(response)

    monkeypatch.setattr(
        supervisor_worker,
        "ReliefWeaveMCPClient",
        lambda: fake_client,
    )

    return fake_client


# --------------------------------------------------
# 1. Valid MCP Response
# --------------------------------------------------

@pytest.mark.anyio
async def test_valid_response_extracts_structured_evidence(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content={
            "query": "Flood emergency response",
            "results": [
                {
                    "content": "Emergency shelter procedures.",
                    "source": "shelter_guide.txt",
                    "score": -3.194,
                }
            ],
            "result_count": 1,
        },
    )

    fake_client = mock_mcp_client(monkeypatch, response)

    evidence = await supervisor_worker._search_knowledge_with_mcp(
        task="Flood emergency response",
        top_k=5,
    )

    assert evidence == [
        {
            "content": "Emergency shelter procedures.",
            "source": "shelter_guide.txt",
            "score": -3.194,
        }
    ]

    assert fake_client.received_query == "Flood emergency response"
    assert fake_client.received_top_k == 5


# --------------------------------------------------
# 2. MCP Error Response
# --------------------------------------------------

@pytest.mark.anyio
async def test_mcp_error_response_raises_runtime_error(monkeypatch):

    response = SimpleNamespace(
        is_error=True,
        structured_content=None,
    )

    mock_mcp_client(monkeypatch, response)

    with pytest.raises(
        RuntimeError,
        match="MCP knowledge search returned an error",
    ):
        await supervisor_worker._search_knowledge_with_mcp(
            task="Flood emergency response"
        )


# --------------------------------------------------
# 3. Missing / Invalid Structured Content
# --------------------------------------------------

@pytest.mark.anyio
async def test_missing_structured_content_raises_value_error(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content=None,
    )

    mock_mcp_client(monkeypatch, response)

    with pytest.raises(
        ValueError,
        match="structured evidence",
    ):
        await supervisor_worker._search_knowledge_with_mcp(
            task="Flood emergency response"
        )


@pytest.mark.anyio
async def test_non_dict_structured_content_raises_value_error(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content=["invalid", "payload"],
    )

    mock_mcp_client(monkeypatch, response)

    with pytest.raises(ValueError):
        await supervisor_worker._search_knowledge_with_mcp(
            task="Flood emergency response"
        )


# --------------------------------------------------
# 4. Results Validation
# --------------------------------------------------

@pytest.mark.anyio
async def test_non_list_results_raises_value_error(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content={
            "results": "invalid results format",
        },
    )

    mock_mcp_client(monkeypatch, response)

    with pytest.raises(
        ValueError,
        match="'results' must be a list",
    ):
        await supervisor_worker._search_knowledge_with_mcp(
            task="Flood emergency response"
        )


@pytest.mark.anyio
async def test_missing_results_returns_empty_evidence(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content={
            "query": "Flood emergency response",
            "result_count": 0,
        },
    )

    mock_mcp_client(monkeypatch, response)

    evidence = await supervisor_worker._search_knowledge_with_mcp(
        task="Flood emergency response"
    )

    assert evidence == []


# --------------------------------------------------
# 5. Invalid Evidence Item Handling
# --------------------------------------------------

@pytest.mark.anyio
async def test_invalid_and_blank_evidence_items_are_skipped(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content={
            "results": [
                None,
                "invalid item",
                {
                    "content": "",
                    "source": "empty.txt",
                    "score": 0.5,
                },
                {
                    "content": "   ",
                    "source": "blank.txt",
                    "score": 0.4,
                },
                {
                    "content": "Valid emergency information.",
                    "source": "emergency_guide.txt",
                    "score": -2.5,
                },
            ],
        },
    )

    mock_mcp_client(monkeypatch, response)

    evidence = await supervisor_worker._search_knowledge_with_mcp(
        task="Flood emergency response"
    )

    assert len(evidence) == 1

    assert evidence[0] == {
        "content": "Valid emergency information.",
        "source": "emergency_guide.txt",
        "score": -2.5,
    }


# --------------------------------------------------
# 6. Missing Source Metadata
# --------------------------------------------------

@pytest.mark.anyio
async def test_missing_source_uses_default_value(monkeypatch):

    response = SimpleNamespace(
        is_error=False,
        structured_content={
            "results": [
                {
                    "content": "Emergency response information.",
                    "score": -1.5,
                }
            ],
        },
    )

    mock_mcp_client(monkeypatch, response)

    evidence = await supervisor_worker._search_knowledge_with_mcp(
        task="Emergency response"
    )

    assert evidence == [
        {
            "content": "Emergency response information.",
            "source": "Unknown source",
            "score": -1.5,
        }
    ]
