
import asyncio
import json
import sys

from mcp import Client, StdioServerParameters


class ReliefWeaveMCPClient:
    """
    MCP client for communicating with the ReliefWeave MCP server.
    """

    def __init__(self):
        self.server_params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "src.mcp.server",
            ],
        )

        self.client = Client(
            self.server_params,
            raise_exceptions=True,
        )

    async def __aenter__(self):
        """Connect to the ReliefWeave MCP server."""

        await self.client.__aenter__()

        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        """Close the MCP client connection."""

        return await self.client.__aexit__(
            exc_type,
            exc_value,
            traceback,
        )

    async def list_tools(self):
        """Discover available MCP tools."""

        return await self.client.list_tools()

    async def list_resources(self):
        """Discover available MCP resources."""

        return await self.client.list_resources()

    async def list_prompts(self):
        """Discover available MCP prompts."""

        return await self.client.list_prompts()

    async def search_knowledge(self, query: str, top_k: int = 5):
        """Call the ReliefWeave knowledge search tool."""

        return await self.client.call_tool(
            "search_emergency_knowledge",
            {
                "query": query,
                "top_k": top_k,
            },
        )

    async def read_knowledge_resource(self, uri: str):
        """Read a knowledge resource."""

        return await self.client.read_resource(uri)

    async def get_emergency_prompt(
        self,
        emergency_type: str,
        location: str,
        situation: str,
    ):
        """Retrieve the emergency response prompt."""

        return await self.client.get_prompt(
            "emergency_response",
            {
                "emergency_type": emergency_type,
                "location": location,
                "situation": situation,
            },
        )

    async def get_evidence_prompt(self, query: str, evidence: str):
        """Retrieve the evidence analysis prompt."""

        return await self.client.get_prompt(
            "analyze_emergency_evidence",
            {
                "query": query,
                "evidence": evidence,
            },
        )


async def main():
    """Demonstrate ReliefWeave MCP client operations."""

    async with ReliefWeaveMCPClient() as client:

        print("\n========== MCP CONNECTION ==========")
        print("Connected to ReliefWeave MCP server.")

        # 1. Discover tools
        print("\n========== AVAILABLE TOOLS ==========")

        tools = await client.list_tools()

        for tool in tools.tools:
            print(f"- {tool.name}: {tool.description}")

        # 2. Discover resources
        print("\n========== AVAILABLE RESOURCES ==========")

        resources = await client.list_resources()

        for resource in resources.resources:
            print(f"- {resource.uri}")

        # 3. Discover prompts
        print("\n========== AVAILABLE PROMPTS ==========")

        prompts = await client.list_prompts()

        for prompt in prompts.prompts:
            print(f"- {prompt.name}: {prompt.description}")

        # 4. Read knowledge catalog
        print("\n========== KNOWLEDGE CATALOG ==========")

        catalog = await client.read_knowledge_resource(
            "reliefweave://knowledge/catalog"
        )

        for content in catalog.contents:
            print(content.text)

        # 5. Retrieve emergency prompt
        print("\n========== EMERGENCY RESPONSE PROMPT ==========")

        prompt = await client.get_emergency_prompt(
            emergency_type="Flood",
            location="Chennai",
            situation="Heavy rainfall and waterlogging",
        )

        for message in prompt.messages:
            print(message.content.text)

        print("\nMCP client demonstration completed.")


if __name__ == "__main__":
    asyncio.run(main())
