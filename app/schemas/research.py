from pydantic import BaseModel, Field, field_validator


class ResearchSource(BaseModel):
    title: str
    url: str
    source_type: str = "official"
    verified: bool = True
    evidence: str | None = None


class ResearchResponse(BaseModel):
    query: str
    application_id: int
    sources: list[ResearchSource]


class ResearchRequest(BaseModel):
    application_id: int = Field(gt=0)
    query: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Query must contain at least 3 characters")
        return value
