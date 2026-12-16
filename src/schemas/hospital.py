from typing import Optional

from pydantic import BaseModel, Field


class HospitalCreateRequest(BaseModel):
    hospital_name: str
    total_beds: int = Field(gt=0)
    available_beds: int = Field(ge=0)


class HospitalCapacityUpdateRequest(BaseModel):
    hospital_id: int = Field(gt=0)
    available_beds: int = Field(ge=0)


class HospitalUpdateRequest(BaseModel):
    """Fields that can be changed on an existing hospital record."""

    hospital_name: Optional[str] = None
    total_beds: Optional[int] = Field(default=None, gt=0)
    available_beds: Optional[int] = Field(default=None, ge=0)
    status: Optional[str] = None
