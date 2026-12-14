from pydantic import BaseModel, Field


class HospitalCreateRequest(BaseModel):
    hospital_name: str
    total_beds: int = Field(gt=0)
    available_beds: int = Field(ge=0)


class HospitalCapacityUpdateRequest(BaseModel):
    hospital_id: int = Field(gt=0)
    available_beds: int = Field(ge=0)