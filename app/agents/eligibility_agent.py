import json
import re

from crewai import Agent

from app.agents.llm import get_formsathi_llm
from app.rag.vector_store import search_documents
from app.services.llm_router import generate_answer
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

    def assess(
        self,
        application,
        conditions: list[str],
        language: str = "English",
    ) -> dict:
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
        decision, matched, missing = self._evaluate_conditions(conditions, evidence)
        explanation = self._explain_decision(
            decision=decision,
            matched=matched,
            missing=missing,
            language=language,
        )
        return {
            "result": decision,
            "explanation": redact_pii(explanation["answer"]),
            "matched_conditions": [redact_pii(value) for value in matched],
            "missing_information": [redact_pii(value) for value in missing],
            "provider": explanation["provider"],
            "sources": sources,
        }

    @staticmethod
    def _evaluate_conditions(
        conditions: list[str],
        evidence: str,
    ) -> tuple[str, list[str], list[str]]:
        """Make the decision with transparent, conservative local logic.

        This is intentionally a baseline evaluator: it marks a condition as
        supported only when most meaningful words occur in the retrieved
        evidence. The LLM is used afterward for explanation, not for changing
        this decision.
        """

        normalized_evidence = re.sub(r"\s+", " ", evidence.lower())
        stop_words = {
            "the", "and", "for", "with", "from", "that", "this", "applicant",
            "must", "should", "have", "has", "required", "eligible", "condition",
        }
        matched: list[str] = []
        missing: list[str] = []
        negative_found = False

        for condition in conditions:
            normalized_condition = condition.lower()
            tokens = [
                token
                for token in re.findall(r"[a-z0-9]+", normalized_condition)
                if len(token) > 2 and token not in stop_words
            ]
            token_matches = sum(
                bool(re.search(rf"\b{re.escape(token)}\b", normalized_evidence))
                for token in tokens
            )
            supported = bool(normalized_condition in normalized_evidence) or (
                bool(tokens) and token_matches / len(tokens) >= 0.65
            )

            sentences = re.split(r"[.!?\n]", normalized_evidence)
            negative_pattern = re.compile(
                r"\b(?:not|no|failed|ineligible|without)\b|\bdoes\s+not\b"
            )
            negative = any(
                any(re.search(rf"\b{re.escape(token)}\b", sentence) for token in tokens)
                and negative_pattern.search(sentence)
                for sentence in sentences
            )
            if negative:
                negative_found = True
                missing.append(condition)
            elif supported:
                matched.append(condition)
            else:
                missing.append(condition)

        if negative_found:
            decision = "not_eligible"
        elif not missing:
            decision = "eligible"
        else:
            decision = "insufficient_information"
        return decision, matched, missing

    def _explain_decision(
        self,
        decision: str,
        matched: list[str],
        missing: list[str],
        language: str,
    ) -> dict:
        prompt = f"""
Explain this preliminary eligibility assessment in {language} using only the
structured decision below. Do not change the decision, invent rules, or claim
government approval. Keep the explanation short and mention that user review
is required.

Decision: {decision}
Supported conditions: {json.dumps(matched, ensure_ascii=False)}
Unverified or negative conditions: {json.dumps(missing, ensure_ascii=False)}
"""
        try:
            output = self.agent.kickoff(prompt)
            return {
                "answer": output.raw,
                "provider": self.agent.llm.last_provider,
            }
        except Exception:
            try:
                return generate_answer(prompt)
            except RuntimeError:
                return {
                    "answer": (
                        f"Preliminary result: {decision}. "
                        f"Supported conditions: {len(matched)}. "
                        f"Unverified or negative conditions: {len(missing)}. "
                        "Review the official requirements before applying."
                    ),
                    "provider": "deterministic",
                }

