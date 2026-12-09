
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class RelevanceAssessment(BaseModel):

    model_config = ConfigDict(extra="forbid")

    document_id: int = Field(ge=0)

    relevance: Literal[
        "relevant",
        "partially_relevant",
        "irrelevant"
    ]

    reason: str = Field(min_length=1)


class RelevanceEvaluation(BaseModel):

    model_config = ConfigDict(extra="forbid")

    assessments: list[RelevanceAssessment]


class SupportEvaluation(BaseModel):

    model_config = ConfigDict(extra="forbid")

    support_status: Literal[
        "supported",
        "partially_supported",
        "unsupported"
    ]

    reason: str = Field(min_length=1)

    unsupported_claims: list[str] = Field(
        default_factory=list
    )

class UsefulnessEvaluation(BaseModel):

    model_config = ConfigDict(extra="forbid")

    usefulness: Literal[
        "useful",
        "partially_useful",
        "not_useful"
    ]

    reason: str = Field(min_length=1)

    missing_information: list[str] = Field(
        default_factory=list
    )