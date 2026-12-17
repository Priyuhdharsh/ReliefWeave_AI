from pydantic import BaseModel, Field


class ResourceCreateRequest(BaseModel):
    resource_name: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=2, max_length=100)
    quantity: int = Field(ge=0)
    available_quantity: int = Field(ge=0)
    location: str = Field(min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    status: str = "AVAILABLE"


class ResourceUpdateRequest(BaseModel):
    resource_name: str | None = None
    category: str | None = None
    quantity: int | None = Field(default=None, ge=0)
    available_quantity: int | None = Field(default=None, ge=0)
    location: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    status: str | None = None


# Backward-compatible names used by existing code.
ResourceCreate = ResourceCreateRequest
ResourceUpdate = ResourceUpdateRequest
