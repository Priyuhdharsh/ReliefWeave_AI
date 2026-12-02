from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class EvidenceAssessment(BaseModel):

    model_config = ConfigDict(extra="forbid")

    document_id: int = Field(ge=0)

    supported_sub_queries: list[int] = Field(
        default_factory=list
    )


class CRAGEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal[
        "correct",
        "ambiguous",
        "incorrect"
    ]

    reason: str = Field(min_length=1)
    supported_sub_queries: list[int] = Field(
        default_factory=list
    )
    missing_sub_queries: list[int] = Field(
        default_factory=list
    )
    evidence: list[EvidenceAssessment] = Field(
        default_factory=list
    )
