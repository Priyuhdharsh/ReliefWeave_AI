from pydantic import BaseModel, Field


class KnowledgeSearchInput(BaseModel):
    """Input schema for MCP knowledge search."""

    query: str = Field(
        min_length=3,
        description="Emergency-related question or search query."
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Maximum number of relevant documents."
    )


class EvidenceItem(BaseModel):
    """Represents one retrieved evidence document."""

    content: str
    source: str
    score: float | None = None


class KnowledgeSearchResult(BaseModel):
    """Structured result returned by MCP knowledge search."""

    query: str
    results: list[EvidenceItem]
    result_count: int = Field(ge=0)
    message: str