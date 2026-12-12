
from pydantic import BaseModel, Field
from mcp.server import MCPServer


class ShelterLookupResult(BaseModel):
    location: str
    shelters: list[str]
    count: int = Field(ge=0)


mcp = MCPServer(
    name="ReliefWeave-MCP",
    instructions="MCP server for ReliefWeave AI emergency support."
)


@mcp.tool()
def get_available_shelters(location: str) -> ShelterLookupResult:
    """Retrieve available emergency shelters for a location."""

    if not location or not location.strip():
        raise ValueError("Location cannot be empty")

    location = location.strip().title()

    shelters_data = {
        "Chennai": ["Shelter A", "Shelter B"],
        "Madurai": ["Shelter C", "Shelter D"]
    }

    available = shelters_data.get(location, [])

    return ShelterLookupResult(
        location=location,
        shelters=available,
        count=len(available)
    )


if __name__ == "__main__":
    mcp.run()
