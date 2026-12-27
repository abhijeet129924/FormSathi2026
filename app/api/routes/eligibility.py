from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.eligibility_agent import EligibilityAgent
from app.db.database import get_db
from app.db.models import Application, EligibilityAssessment
from app.schemas.eligibility import EligibilityRequest, EligibilityResponse


router = APIRouter(prefix="/eligibility", tags=["Eligibility"])
eligibility_agent = EligibilityAgent()


@router.post("/assess", response_model=EligibilityResponse)
def assess_eligibility(
    request: EligibilityRequest,
    db: Session = Depends(get_db),
):
    application = db.query(Application).filter(
        Application.id == request.application_id
    ).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        result = eligibility_agent.assess(
            application,
            request.conditions,
            request.language,
        )
        assessment = EligibilityAssessment(
            application_id=request.application_id,
            result=result["result"],
            explanation=result["explanation"],
            matched_conditions=result["matched_conditions"],
            missing_information=result["missing_information"],
        )
        db.add(assessment)
        db.commit()
        db.refresh(assessment)
    except RuntimeError:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Eligibility assessment is unavailable. Check AI configuration.",
        )
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to assess eligibility.")

    return {
        "assessment_id": assessment.id,
        "application_id": assessment.application_id,
        "language": request.language,
        "result": assessment.result,
        "explanation": assessment.explanation,
        "matched_conditions": assessment.matched_conditions or [],
        "missing_information": assessment.missing_information or [],
        "provider": result["provider"],
        "sources": result["sources"],
    }
