
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.rag.vector_store import index_document
from app.core.config import settings
from app.db.database import get_db
from app.db.models import Application, Document
from app.documents.extractor import extract_pdf_text

router = APIRouter(prefix="/documents", tags=["Documents"])

MAX_SIZE = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


def classify_document(text: str, filename: str) -> str:
    """Assign a transparent category using filename and extracted text cues."""

    corpus = f"{filename} {text}".lower()
    categories = (
        ("scholarship", ("scholarship", "fellowship", "fee reimbursement")),
        ("certificate", ("certificate", "caste certificate", "income certificate")),
        ("college_admission", ("admission", "enrollment", "college")),
        ("university_exam", ("examination form", "exam form", "semester", "university")),
    )
    for category, keywords in categories:
        if any(keyword in corpus for keyword in keywords):
            return category
    return "application_form"


@router.post("/upload")
async def upload_document(
    application_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    # Validate application
    application = db.query(Application).filter(
        Application.id == application_id
    ).first()

    if not application:
        raise HTTPException(404, "Application not found")

    # Validate PDF
    if Path(file.filename or "").suffix.lower() != ".pdf":
        raise HTTPException(400, "Only PDF files are allowed")

    upload_dir = Path(settings.UPLOAD_DIRECTORY)
    upload_dir.mkdir(parents=True, exist_ok=True)

    safe_name = f"{uuid.uuid4()}.pdf"
    file_path = upload_dir / safe_name

    try:
        content = await file.read(MAX_SIZE + 1)

        if len(content) > MAX_SIZE:
            raise HTTPException(413, "File exceeds 15 MB limit")

        if not content.startswith(b"%PDF-"):
            raise HTTPException(400, "Invalid PDF file")

        file_path.write_bytes(content)

        result = extract_pdf_text(str(file_path))

        if not result["text"]:
            raise HTTPException(422, "No readable text found in PDF")

        document = Document(
            application_id=application_id,
            filename=file.filename,
            file_path=str(file_path),
            document_type=classify_document(result["text"], file.filename or ""),
            extraction_status="completed",
        )

        db.add(document)
        db.flush()

        chunk_count = index_document(
            text=result["text"],
            application_id=application_id,
            document_id=document.id,
            filename=document.filename,
        )

        application.status = "documents_uploaded"
        db.commit()
        db.refresh(document)
        

        return {
            "message": "Document uploaded successfully",
            "document_id": document.id,
            "indexed_chunks": chunk_count,
            "filename": document.filename,
            "document_type": document.document_type,
            "pages": result["pages"],
            "extraction_method": result["method"]
        }

    except HTTPException:
        file_path.unlink(missing_ok=True)
        raise
    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(500, "Document processing failed")
    finally:
        await file.close()
