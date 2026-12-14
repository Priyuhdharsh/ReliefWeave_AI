from pydantic import BaseModel, Field

class HospitalCapacityUpdateRequest(BaseModel):
    hospital_id: int = Field(gt=0)
    available_beds: int = Field(ge=0)