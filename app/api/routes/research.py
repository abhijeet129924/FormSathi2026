from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Application, ResearchSource
from app.schemas.research import ResearchRequest, ResearchResponse
from app.services.research_service import (
    ResearchProviderError,
    search_official_sources,
)


router = APIRouter(prefix="/research", tags=["Official Research"])


@router.post("/official", response_model=ResearchResponse)
def research_official_sources(
    request: ResearchRequest,
    db: Session = Depends(get_db),
):
    application = db.query(Application.id).filter(
        Application.id == request.application_id
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        sources = search_official_sources(request.query, request.top_k)
    except ResearchProviderError:
        raise HTTPException(
            status_code=503,
            detail="Official research is unavailable. Check configuration and quotas.",
        )

    records = [
        ResearchSource(
            application_id=request.application_id,
            title=source.title,
            url=source.url,
            source_type="official",
            verified=True,
            evidence=source.evidence,
        )
        for source in sources
    ]
    db.add_all(records)
    db.commit()

    return {
        "query": request.query,
        "application_id": request.application_id,
        "sources": [
            {
                "title": source.title,
                "url": source.url,
                "source_type": "official",
                "verified": True,
                "evidence": source.evidence,
            }
            for source in sources
        ],
    }
