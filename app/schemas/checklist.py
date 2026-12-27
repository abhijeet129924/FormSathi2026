from pydantic import BaseModel, ConfigDict, Field


class ChecklistGenerateRequest(BaseModel):
    application_id: int = Field(gt=0)
    required_documents: list[str] = Field(min_length=1, max_length=50)


class ChecklistItemUpdate(BaseModel):
    is_available: bool


class ChecklistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    document_name: str
    required: bool
    is_available: bool


class ChecklistResponse(BaseModel):
    application_id: int
    total_items: int
    completed_items: int
    completion_percentage: float
    items: list[ChecklistItemResponse]
