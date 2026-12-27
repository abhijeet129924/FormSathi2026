from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.applications import Language
from app.schemas.agents import AgentSource


class EligibilityRequest(BaseModel):
    application_id: int = Field(gt=0)
    conditions: list[str] = Field(min_length=1, max_length=20)
    language: Language = "English"

    @field_validator("conditions")
    @classmethod
    def normalize_conditions(cls, values: list[str]) -> list[str]:
        normalized = [" ".join(value.split()) for value in values]
        if any(len(value) < 3 for value in normalized):
            raise ValueError("Each condition must contain at least 3 characters")
        return normalized


class EligibilityResult(BaseModel):
    result: Literal["eligible", "not_eligible", "insufficient_information"]
    explanation: str
    matched_conditions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


class EligibilityResponse(EligibilityResult):
    assessment_id: int
    application_id: int
    language: Language
    provider: str
    sources: list[AgentSource]
