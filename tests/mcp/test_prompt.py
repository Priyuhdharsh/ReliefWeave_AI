
import pytest
from mcp import Client

from src.mcp.server import mcp


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_list_emergency_prompts():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.list_prompts()

    prompt_names = {
        prompt.name
        for prompt in result.prompts
    }

    assert "emergency_response" in prompt_names
    assert "analyze_emergency_evidence" in prompt_names


@pytest.mark.anyio
async def test_get_emergency_response_prompt():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.get_prompt(
            "emergency_response",
            {
                "emergency_type": "Flood",
                "location": "Chennai",
                "situation": "Heavy rainfall and waterlogging",
            },
        )

    assert result.messages

    prompt_text = result.messages[0].content.text

    assert "Flood" in prompt_text
    assert "Chennai" in prompt_text
    assert "Heavy rainfall and waterlogging" in prompt_text
    assert "Immediate safety priorities" in prompt_text


@pytest.mark.anyio
async def test_get_evidence_analysis_prompt():
    async with Client(mcp, raise_exceptions=True) as client:
        result = await client.get_prompt(
            "analyze_emergency_evidence",
            {
                "query": "What are the flood safety measures?",
                "evidence": "Move people to higher ground.",
            },
        )

    assert result.messages

    prompt_text = result.messages[0].content.text

    assert "flood safety measures" in prompt_text
    assert "Move people to higher ground." in prompt_text
    assert "Key findings" in prompt_text
    assert "insufficient" in prompt_text.lower()
