from pydantic import BaseModel, Field
from crewai.flow.flow import Flow, listen, start


class ApplicationFlowState(BaseModel):
    # CrewAI creates the initial state before request inputs are applied.
    application_id: int = Field(default=0, ge=0)
    language: str = "English"
    steps_completed: list[str] = Field(default_factory=list)
    status: str = "started"


class ApplicationPreparationFlow(Flow[ApplicationFlowState]):
    """Small orchestration harness for a reviewable application preparation run."""

    initial_state = ApplicationFlowState

    @start()
    def initialize(self):
        self.state.steps_completed.append("workflow_initialized")
        return self.state.application_id

    @listen("initialize")
    def prepare_review(self, application_id: int):
        self.state.steps_completed.append("document_and_requirement_review_pending")
        self.state.status = "awaiting_agent_steps"
        return {
            "application_id": application_id,
            "language": self.state.language,
            "steps_completed": self.state.steps_completed,
            "status": self.state.status,
        }
