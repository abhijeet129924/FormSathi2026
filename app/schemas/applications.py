from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Language = Literal["English", "Hindi", "Marathi"]


class ApplicationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    application_type: str = Field(min_length=1, max_length=100)
    language: Language = "English"
    user_details: dict | None = None


class ApplicationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    application_type: str | None = Field(default=None, min_length=1, max_length=100)
    language: Language | None = None
    status: str | None = Field(default=None, min_length=1, max_length=50)
    user_details: dict | None = None


class ApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    application_type: str
    language: Language
    status: str
    user_details: dict | None = None
    created_at: datetime
    updated_at: datetime


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    role: Literal["user", "assistant"]
    content: str
    agent: str | None = None
    provider: str | None = None
    created_at: datetime


class ApplicationPreparationRequest(BaseModel):
    language: Language = "English"


class ApplicationPreparationResponse(BaseModel):
    application_id: int
    language: Language
    steps_completed: list[str]
    status: str
