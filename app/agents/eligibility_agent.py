import json

from crewai import Agent

from app.agents.llm import get_formsathi_llm
from app.rag.vector_store import search_documents
from app.schemas.eligibility import EligibilityResult
from app.services.pii_redactor import redact_pii


class EligibilityAgent:
    """Make a preliminary, evidence-based eligibility assessment."""

    def __init__(self) -> None:
        self.agent = Agent(
            role="Preliminary eligibility assessment assistant",
            goal=(
                "Compare explicit eligibility conditions with supplied evidence. "
                "Never invent rules or make a final government decision."
            ),
            backstory=(
                "You carefully assess application evidence for missing information. "
                "When evidence is incomplete, you choose insufficient_information."
            ),
            llm=get_formsathi_llm(),
            verbose=False,
            allow_delegation=False,
            max_iter=2,
        )

    def assess(self, application, conditions: list[str]) -> dict:
        query = "eligibility requirements " + " ".join(conditions)
        search_results = search_documents(
            query=query,
            application_id=application.id,
            top_k=5,
        )
        documents = search_results.get("documents", [[]])[0]
        metadatas = search_results.get("metadatas", [[]])[0]
        sources = []
        evidence_parts = []

        for index, content in enumerate(documents or []):
            metadata = metadatas[index] if index < len(metadatas) else {}
            filename = str(metadata.get("filename", "uploaded document"))
            chunk_index = int(metadata.get("chunk_index", index))
            evidence_parts.append(
                f"Source: {filename}\nContent: {redact_pii(content)}"
            )
            sources.append(
                {
                    "title": filename,
                    "filename": filename,
                    "chunk_index": chunk_index,
                }
            )

        if not evidence_parts:
            return {
                "result": "insufficient_information",
                "explanation": "No application evidence is available for assessment.",
                "matched_conditions": [],
                "missing_information": conditions,
                "provider": "none",
                "sources": sources,
            }

        evidence = "\n\n".join(evidence_parts)
        prompt = f"""
Perform a preliminary eligibility assessment using only the supplied evidence.

This is not a final government decision and must not be presented as one.
Do not invent eligibility rules or infer facts that are not in the evidence.
Choose insufficient_information whenever any required condition cannot be verified.
Do not include personal identifiers in the response.

Return JSON matching this schema:
{{
  "result": "eligible" | "not_eligible" | "insufficient_information",
  "explanation": "short evidence-based explanation",
  "matched_conditions": ["conditions supported by evidence"],
  "missing_information": ["conditions that cannot be verified"]
}}

CONDITIONS TO CHECK:
{json.dumps(conditions, ensure_ascii=False)}

APPLICATION EVIDENCE:
{evidence}
"""
        output = self.agent.kickoff(prompt, response_format=EligibilityResult)
        parsed = self._parse_result(output.raw)
        parsed = self._redact_result(parsed)
        return {
            **parsed.model_dump(),
            "provider": self.agent.llm.last_provider,
            "sources": sources,
        }

    @staticmethod
    def _parse_result(raw: str) -> EligibilityResult:
        cleaned = raw.strip()
        if cleaned.startswith("Final Answer:"):
            cleaned = cleaned[len("Final Answer:"):].strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").removeprefix("json").strip()

        try:
            return EligibilityResult.model_validate_json(cleaned)
        except ValueError:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start < 0 or end <= start:
                raise RuntimeError("Eligibility agent returned invalid structured output")
            return EligibilityResult.model_validate_json(cleaned[start:end + 1])

    @staticmethod
    def _redact_result(result: EligibilityResult) -> EligibilityResult:
        return EligibilityResult(
            result=result.result,
            explanation=redact_pii(result.explanation),
            matched_conditions=[redact_pii(value) for value in result.matched_conditions],
            missing_information=[redact_pii(value) for value in result.missing_information],
        )
