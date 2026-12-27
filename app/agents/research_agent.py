from crewai import Agent

from app.agents.llm import get_formsathi_llm
from app.agents.tasks import official_research_task
from app.services.research_service import search_official_sources
from app.services.pii_redactor import redact_pii


class ResearchAgent:
    """Find and summarize official Indian government sources."""

    name = "research"

    def __init__(self) -> None:
        self.agent = Agent(
            role="Official government research assistant",
            goal="Summarize only the supplied official-source snippets and never invent rules.",
            backstory=(
                "You research Indian government procedures using approved HTTPS "
                "gov.in and nic.in sources."
            ),
            llm=get_formsathi_llm(),
            verbose=False,
            allow_delegation=False,
            max_iter=2,
        )
        self.task_factory = official_research_task

    def answer(
        self,
        question: str,
        application_id: int,
        language: str = "English",
    ) -> dict:
        del application_id  # Kept for a consistent supervisor interface.
        sources = search_official_sources(question, top_k=5)
        if not sources:
            return {
                "answer": "I could not find a matching official government source.",
                "provider": "none",
                "sources": [],
            }

        evidence = "\n\n".join(
            f"Title: {source.title}\nURL: {source.url}\nSnippet: {source.evidence or 'No snippet available.'}"
            for source in sources
        )
        prompt = f"""
Answer the user's question using only these official-source results.
Respond in {language}.
Do not invent eligibility rules, fees, deadlines, or legal requirements.
If the snippets do not establish an answer, say that the user should open the source.

OFFICIAL SOURCE RESULTS:
{evidence}

USER QUESTION:
{redact_pii(question)}
"""
        output = self.agent.kickoff(prompt)
        return {
            "answer": output.raw,
            "provider": self.agent.llm.last_provider,
            "sources": [
                {
                    "title": source.title,
                    "url": source.url,
                }
                for source in sources
            ],
        }
