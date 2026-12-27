from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import Application, FormDraft
from app.schemas.drafts import DraftCreate, DraftResponse, DraftStatusUpdate


router = APIRouter(prefix="/drafts", tags=["Application Drafts"])


@router.post("", response_model=DraftResponse, status_code=201)
def create_draft(request: DraftCreate, db: Session = Depends(get_db)):
    if not db.query(Application.id).filter(Application.id == request.application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    draft = FormDraft(
        application_id=request.application_id,
        draft_data=request.draft_data,
        approval_status="pending_review",
    )
    db.add(draft)
    application = db.get(Application, request.application_id)
    application.status = "draft_pending_review"
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/{application_id}", response_model=list[DraftResponse])
def list_drafts(application_id: int, db: Session = Depends(get_db)):
    if not db.query(Application.id).filter(Application.id == application_id).first():
        raise HTTPException(status_code=404, detail="Application not found")
    return (
        db.query(FormDraft)
        .filter(FormDraft.application_id == application_id)
        .order_by(FormDraft.created_at.desc())
        .all()
    )


@router.patch("/{draft_id}", response_model=DraftResponse)
def update_draft_status(
    draft_id: int,
    request: DraftStatusUpdate,
    db: Session = Depends(get_db),
):
    draft = db.get(FormDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    draft.approval_status = request.approval_status
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/{draft_id}/download", response_class=FileResponse)
def download_draft(draft_id: int, db: Session = Depends(get_db)):
    draft = db.get(FormDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    draft_dir = Path(settings.DRAFT_DIRECTORY)
    draft_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = draft_dir / f"draft-{draft.id}.pdf"
    document = canvas.Canvas(str(pdf_path), pagesize=A4)
    width, height = A4
    y = height - 50
    document.setTitle(f"FormSathi application draft {draft.id}")
    document.setFont("Helvetica-Bold", 14)
    document.drawString(50, y, "FormSathi application draft")
    y -= 30
    document.setFont("Helvetica", 10)
    document.drawString(
        50,
        y,
        f"Status: {draft.approval_status}; review before external submission",
    )
    y -= 25

    for key, value in draft.draft_data.items():
        text = f"{key}: {value}"
        for line in text.splitlines() or [text]:
            if y < 50:
                document.showPage()
                document.setFont("Helvetica", 10)
                y = height - 50
            document.drawString(50, y, line[:130])
            y -= 16
    document.save()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"formsathi-draft-{draft.id}.pdf",
    )
