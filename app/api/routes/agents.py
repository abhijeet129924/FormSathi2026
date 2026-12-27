from fastapi import APIRouter, Depends, HTTPException
import logging
from sqlalchemy.orm import Session

from app.agents.document_agent import NoDocumentEvidence
from app.agents.supervisor import SupervisorAgent
from app.db.database import get_db
from app.db.models import Application, ConversationMessage
from app.schemas.agents import AgentRequest, AgentResponse
from app.services.research_service import ResearchProviderError


router = APIRouter(prefix="/agents", tags=["Agent Supervisor"])
supervisor = SupervisorAgent()
logger = logging.getLogger(__name__)


@router.post("/ask", response_model=AgentResponse)
def ask_agents(request: AgentRequest, db: Session = Depends(get_db)):
    try:
        if not db.query(Application.id).filter(
            Application.id == request.application_id
        ).first():
            raise HTTPException(status_code=404, detail="Application not found")
        result = supervisor.answer(
            question=request.question,
            application_id=request.application_id,
            mode=request.mode,
            language=request.language,
        )
        response = {
            "question": request.question,
            **result,
        }
        db.add_all(
            [
                ConversationMessage(
                    application_id=request.application_id,
                    role="user",
                    content=request.question,
                ),
                ConversationMessage(
                    application_id=request.application_id,
                    role="assistant",
                    content=response["answer"],
                    agent=response["agent"],
                    provider=response["provider"],
                ),
            ]
        )
        db.commit()
        return response
    except HTTPException:
        raise
    except NoDocumentEvidence:
        raise HTTPException(
            status_code=404,
            detail="No relevant document information found.",
        )
    except ResearchProviderError:
        raise HTTPException(
            status_code=503,
            detail="Official research is unavailable. Check configuration and quotas.",
        )
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI providers are unavailable. Check configuration and quotas.",
        )
    except Exception:
        logger.exception("Agent request failed")
        raise HTTPException(status_code=500, detail="Unable to process your request.")
