from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.applications import Language


class AgentRequest(BaseModel):
    application_id: int = Field(gt=0)
    question: str = Field(min_length=3, max_length=1000)
    mode: Literal["auto", "documents", "official_research"] = "auto"
    language: Language = "English"

    @field_validator("question")
    @classmethod
    def normalize_question(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Question must contain at least 3 characters")
        return value


class AgentSource(BaseModel):
    title: str
    url: str | None = None
    filename: str | None = None
    chunk_index: int | None = Field(default=None, ge=0)


class AgentResponse(BaseModel):
    question: str
    answer: str
    agent: Literal["document", "research"]
    provider: str
    sources: list[AgentSource]
