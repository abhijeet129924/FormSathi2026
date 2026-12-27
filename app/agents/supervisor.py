from app.agents.document_agent import DocumentAgent
from app.agents.research_agent import ResearchAgent


RESEARCH_MARKERS = (
    "official",
    "government website",
    "notification",
    "circular",
    "regulation",
    "rule",
    "deadline",
    "latest",
    "current",
)


class SupervisorAgent:
    """Route each request to one bounded specialist agent."""

    def __init__(self) -> None:
        self.document_agent = DocumentAgent()
        self.research_agent = ResearchAgent()

    def choose_agent(self, question: str, mode: str = "auto") -> str:
        if mode == "documents":
            return "document"
        if mode == "official_research":
            return "research"
        lowered = question.lower()
        return (
            "research"
            if any(marker in lowered for marker in RESEARCH_MARKERS)
            else "document"
        )

    def answer(
        self,
        question: str,
        application_id: int,
        mode: str = "auto",
        language: str = "English",
    ) -> dict:
        selected = self.choose_agent(question, mode)
        if selected == "research":
            result = self.research_agent.answer(question, application_id, language)
        else:
            result = self.document_agent.answer(question, application_id, language)
        result["agent"] = selected
        return result
