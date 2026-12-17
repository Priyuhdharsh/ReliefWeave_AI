from pydantic import BaseModel, Field


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5)
    location: str = Field(min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    severity: str = "MEDIUM"
    affected_people: int = Field(default=0, ge=0)
    status: str = "REPORTED"


class IncidentUpdateRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    location: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    severity: str | None = None
    affected_people: int | None = Field(default=None, ge=0)
    status: str | None = None


# Backward-compatible names used by existing code.
IncidentCreate = IncidentCreateRequest
IncidentUpdate = IncidentUpdateRequest
