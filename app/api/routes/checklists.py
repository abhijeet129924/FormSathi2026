from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.checklist_agent import ChecklistAgent
from app.db.database import get_db
from app.db.models import Application, ChecklistItem, Document
from app.schemas.checklist import (
    ChecklistGenerateRequest,
    ChecklistItemResponse,
    ChecklistItemUpdate,
    ChecklistResponse,
)


router = APIRouter(prefix="/checklists", tags=["Checklists"])
checklist_agent = ChecklistAgent()


def build_response(application_id: int, items: list[ChecklistItem]) -> ChecklistResponse:
    completed = sum(1 for item in items if item.is_available)
    total = len(items)
    return ChecklistResponse(
        application_id=application_id,
        total_items=total,
        completed_items=completed,
        completion_percentage=round((completed / total) * 100, 2) if total else 0.0,
        items=[ChecklistItemResponse.model_validate(item) for item in items],
    )


@router.post("/generate", response_model=ChecklistResponse)
def generate_checklist(
    request: ChecklistGenerateRequest,
    db: Session = Depends(get_db),
):
    if not db.query(Application.id).filter(Application.id == request.application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")

    uploaded = (
        db.query(Document.filename)
        .filter(Document.application_id == request.application_id)
        .all()
    )
    existing = {
        item.document_name: item
        for item in db.query(ChecklistItem)
        .filter(ChecklistItem.application_id == request.application_id)
        .all()
    }
    generated = checklist_agent.build_items(
        request.required_documents,
        [row[0] for row in uploaded],
    )
    for item_data in generated:
        item = existing.get(item_data["document_name"])
        if item:
            item.required = item_data["required"]
            item.is_available = item_data["is_available"]
        else:
            db.add(
                ChecklistItem(
                    application_id=request.application_id,
                    **item_data,
                )
            )
    db.commit()
    items = (
        db.query(ChecklistItem)
        .filter(ChecklistItem.application_id == request.application_id)
        .order_by(ChecklistItem.id.asc())
        .all()
    )
    return build_response(request.application_id, items)


@router.get("/{application_id}", response_model=ChecklistResponse)
def get_checklist(application_id: int, db: Session = Depends(get_db)):
    if not db.query(Application.id).filter(Application.id == application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    items = (
        db.query(ChecklistItem)
        .filter(ChecklistItem.application_id == application_id)
        .order_by(ChecklistItem.id.asc())
        .all()
    )
    return build_response(application_id, items)


@router.patch("/items/{item_id}", response_model=ChecklistItemResponse)
def update_checklist_item(
    item_id: int,
    request: ChecklistItemUpdate,
    db: Session = Depends(get_db),
):
    item = db.get(ChecklistItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    item.is_available = request.is_available
    db.commit()
    db.refresh(item)
    return item
