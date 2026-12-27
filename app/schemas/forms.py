from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.applications import Language


FieldType = Literal["text", "email", "phone", "number", "date"]


class FormFieldDefinition(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=255)
    required: bool = True
    field_type: FieldType = "text"


class FormGuideRequest(BaseModel):
    application_id: int = Field(gt=0)
    fields: list[FormFieldDefinition] = Field(min_length=1, max_length=100)
    answers: dict = Field(default_factory=dict)
    language: Language = "English"


class FormGuideResponse(BaseModel):
    application_id: int
    language: Language
    normalized_answers: dict
    missing_fields: list[FormFieldDefinition]
    invalid_fields: dict[str, str]
    next_field: FormFieldDefinition | None
    progress_percentage: float
    ready_for_draft: bool


class FormDiscoverRequest(BaseModel):
    application_id: int = Field(gt=0)
    language: Language = "English"


class FormDiscoverResponse(BaseModel):
    application_id: int
    language: Language
    fields: list[FormFieldDefinition]
    source_filenames: list[str]
