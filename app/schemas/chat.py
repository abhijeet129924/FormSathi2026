from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.applications import Language


class ChatRequest(BaseModel):
    """Question submitted to the document-grounded assistant."""

    application_id: int = Field(gt=0, description="Application to search")
    question: str = Field(
        min_length=3,
        max_length=1000,
        description="Question to answer from the application's documents",
    )
    language: Language = "English"

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Question must contain at least 3 characters")
        return value


class ChatSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    chunk_index: int = Field(ge=0)


class ChatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str
    provider: str
    sources: list[ChatSource]
