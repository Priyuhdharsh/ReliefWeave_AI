from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class TaskResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    task_id: int = Field(ge=1)

    task: str = Field(min_length=1)

    status: Literal["pending", "completed", "failed"]

    retrieved_documents: int = Field(ge=0)

    result: str = Field(min_length=1)
    
    evidence_status: Literal[
    "supported",
    "partially_supported",
    "not_found"
]