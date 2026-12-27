from typing import Any

from pydantic import BaseModel

from crewai.llms.base_llm import BaseLLM

from app.services.llm_router import generate_answer


class FormSathiLLM(BaseLLM):
    """Small CrewAI-compatible adapter over FormSathi's provider fallback."""

    model = "formsathi-groq-gemini-router"

    def __init__(self) -> None:
        super().__init__(
            model=self.model,
            temperature=0.2,
            provider="formsathi",
        )
        self.last_provider = "unknown"

    def supports_function_calling(self) -> bool:
        """Use text-based structured output with the existing provider router."""

        return False

    def call(
        self,
        messages: str | list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        callbacks: list[Any] | None = None,
        available_functions: dict[str, Any] | None = None,
        from_task: Any | None = None,
        from_agent: Any | None = None,
        response_model: type[BaseModel] | None = None,
    ) -> str:
        del tools, callbacks, available_functions, from_task, from_agent, response_model

        if isinstance(messages, str):
            prompt = messages
        else:
            prompt = "\n\n".join(
                str(message.get("content", "")) for message in messages
            )

        result = generate_answer(prompt)
        self.last_provider = str(result.get("provider", "unknown"))
        answer = str(result["answer"]).strip()
        if not answer:
            raise RuntimeError("The LLM returned an empty answer")

        # CrewAI's lightweight agent parser expects an explicit final answer.
        return answer if answer.startswith("Final Answer:") else f"Final Answer: {answer}"


def get_formsathi_llm() -> FormSathiLLM:
    return FormSathiLLM()
