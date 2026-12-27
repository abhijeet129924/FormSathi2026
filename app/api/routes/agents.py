from fastapi import APIRouter, HTTPException
import logging

from app.agents.document_agent import NoDocumentEvidence
from app.agents.supervisor import SupervisorAgent
from app.schemas.agents import AgentRequest, AgentResponse
from app.services.research_service import ResearchProviderError


router = APIRouter(prefix="/agents", tags=["Agent Supervisor"])
supervisor = SupervisorAgent()
logger = logging.getLogger(__name__)


@router.post("/ask", response_model=AgentResponse)
def ask_agents(request: AgentRequest):
    try:
        result = supervisor.answer(
            question=request.question,
            application_id=request.application_id,
            mode=request.mode,
        )
        return {
            "question": request.question,
            **result,
        }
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
