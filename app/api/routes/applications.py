from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Application, ConversationMessage, Document
from app.flows.application_flow import ApplicationPreparationFlow
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationPreparationRequest,
    ApplicationPreparationResponse,
    ApplicationResponse,
    ApplicationUpdate,
    ConversationResponse,
)
from app.schemas.documents import DocumentResponse


router = APIRouter(prefix="/applications", tags=["Applications"])


@router.post("", response_model=ApplicationResponse, status_code=201)
def create_application(
    request: ApplicationCreate,
    db: Session = Depends(get_db),
):
    application = Application(**request.model_dump())
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


@router.get("", response_model=list[ApplicationResponse])
def list_applications(db: Session = Depends(get_db)):
    return db.query(Application).order_by(Application.created_at.desc()).all()


@router.get("/{application_id}", response_model=ApplicationResponse)
def get_application(application_id: int, db: Session = Depends(get_db)):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


@router.patch("/{application_id}", response_model=ApplicationResponse)
def update_application(
    application_id: int,
    request: ApplicationUpdate,
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    for field, value in request.model_dump(exclude_unset=True).items():
        setattr(application, field, value)
    db.commit()
    db.refresh(application)
    return application


@router.get("/{application_id}/history", response_model=list[ConversationResponse])
def application_history(application_id: int, db: Session = Depends(get_db)):
    if not db.query(Application.id).filter(Application.id == application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    return (
        db.query(ConversationMessage)
        .filter(ConversationMessage.application_id == application_id)
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )


@router.get("/{application_id}/documents", response_model=list[DocumentResponse])
def application_documents(application_id: int, db: Session = Depends(get_db)):
    if not db.query(Application.id).filter(Application.id == application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    return (
        db.query(Document)
        .filter(Document.application_id == application_id)
        .order_by(Document.created_at.desc())
        .all()
    )


@router.post(
    "/{application_id}/prepare",
    response_model=ApplicationPreparationResponse,
)
def prepare_application(
    application_id: int,
    request: ApplicationPreparationRequest,
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    flow = ApplicationPreparationFlow()
    result = flow.kickoff(
        inputs={
            "application_id": application_id,
            "language": request.language,
        }
    )
    state = result if isinstance(result, dict) else flow.state.model_dump()
    application.status = "workflow_review_pending"
    db.commit()
    return state
