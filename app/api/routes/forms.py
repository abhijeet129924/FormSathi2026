from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.form_agent import FormAssistanceAgent
from app.db.database import get_db
from app.db.models import Application
from app.schemas.forms import (
    FormDiscoverRequest,
    FormDiscoverResponse,
    FormGuideRequest,
    FormGuideResponse,
)


router = APIRouter(prefix="/forms", tags=["Form Assistance"])
form_agent = FormAssistanceAgent()


@router.post("/discover-fields", response_model=FormDiscoverResponse)
def discover_form_fields(
    request: FormDiscoverRequest,
    db: Session = Depends(get_db),
):
    if not db.query(Application.id).filter(Application.id == request.application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    return form_agent.discover_fields(request.application_id, request.language)


@router.post("/guide", response_model=FormGuideResponse)
def guide_form(
    request: FormGuideRequest,
    db: Session = Depends(get_db),
):
    if not db.query(Application.id).filter(Application.id == request.application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    return form_agent.guide(
        application_id=request.application_id,
        fields=request.fields,
        answers=request.answers,
        language=request.language,
    )
