
import logging

from groq import Groq
from google import genai

from app.core.config import settings


logger = logging.getLogger(__name__)


def _safe_error(error: Exception) -> str:
    """Return a bounded provider error without leaking configured secrets."""

    message = str(error)
    for secret in (settings.GROQ_API_KEY, settings.GEMINI_API_KEY):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message[:500]


def generate_with_groq(prompt: str) -> str:
    client = Groq(api_key=settings.GROQ_API_KEY)

    response = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are FormSathi, an Indian government application assistant. Answer accurately using the supplied evidence. If evidence is insufficient, say so. Never invent government rules."
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        temperature=0.2,
    )

    return response.choices[0].message.content


def generate_with_gemini(prompt: str) -> str:
    client = genai.Client(api_key=settings.GEMINI_API_KEY)

    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=(
            "You are FormSathi, an Indian government application "
            "assistant. Use supplied evidence, do not invent rules, "
            "and clearly state when evidence is insufficient.\n\n"
            + prompt
        ),
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    return response.text


def generate_answer(prompt: str) -> dict:
    """Groq primary, Gemini fallback."""

    if settings.GROQ_API_KEY:
        try:
            answer = generate_with_groq(prompt)

            return {
                "answer": answer,
                "provider": "groq",
            }

        except Exception as error:
            logger.warning(
                "Groq request failed (%s): %s",
                type(error).__name__,
                _safe_error(error),
            )

    if settings.GEMINI_API_KEY:
        try:
            answer = generate_with_gemini(prompt)

            return {
                "answer": answer,
                "provider": "gemini",
            }

        except Exception as error:
            logger.warning(
                "Gemini request failed (%s): %s",
                type(error).__name__,
                _safe_error(error),
            )

    logger.error("No usable LLM provider is configured or available")
    raise RuntimeError("All configured LLM providers failed")
