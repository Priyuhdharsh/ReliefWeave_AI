from pydantic import BaseModel, Field


class ShelterCreateRequest(BaseModel):
    shelter_name: str = Field(min_length=2, max_length=150)
    location: str = Field(min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    capacity: int = Field(ge=0)
    occupied_count: int = Field(default=0, ge=0)
    status: str = "OPEN"


class ShelterUpdateRequest(BaseModel):
    shelter_name: str | None = None
    location: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    capacity: int | None = Field(default=None, ge=0)
    occupied_count: int | None = Field(default=None, ge=0)
    status: str | None = None


# Backward-compatible names used by existing code.
ShelterCreate = ShelterCreateRequest
ShelterUpdate = ShelterUpdateRequest
