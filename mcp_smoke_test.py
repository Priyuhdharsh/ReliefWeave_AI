import asyncio
from src.mcp.client import ReliefWeaveMCPClient

async def main():
    async with ReliefWeaveMCPClient() as client:
        print("Starting MCP knowledge search...")

        response = await client.search_knowledge(
            query="Chennai flood emergency shelter",
            top_k=2,
        )

        print("MCP SEARCH COMPLETED")
        print("Is error:", response.is_error)
        print("Structured content:", response.structured_content)
        print("Response:", response.content)

asyncio.run(main())