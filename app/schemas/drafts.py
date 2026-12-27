from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DraftStatus = Literal["pending_review", "approved", "rejected"]


class DraftCreate(BaseModel):
    application_id: int = Field(gt=0)
    draft_data: dict


class DraftStatusUpdate(BaseModel):
    approval_status: DraftStatus


class DraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    draft_data: dict
    approval_status: DraftStatus
    created_at: datetime
