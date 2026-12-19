
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentMapEntity(BaseModel):
    """A database-backed entity selected by the AI for map display."""

    model_config = ConfigDict(extra="forbid")

    entity_type: Literal[
        "incident",
        "hospital",
        "shelter",
        "resource",
    ]

    entity_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=200)

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    status: str = Field(min_length=1, max_length=50)

    priority: Literal["critical", "high", "medium", "low"]

    evidence_source: str = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError(
                "Latitude and longitude must both be provided or both be None."
            )
        return self


class AgentMapResponse(BaseModel):
    """Structured map information returned by the agent workflow."""

    model_config = ConfigDict(extra="forbid")

    goal: str = Field(min_length=1)
    summary: str = Field(min_length=1)

    evidence_status: Literal[
        "supported",
        "partially_supported",
        "not_found",
    ]

    map_entities: list[AgentMapEntity] = Field(default_factory=list)
