from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.services.pii_redactor import redact_pii


SERPAPI_URL = "https://serpapi.com/search.json"
OFFICIAL_DOMAINS = ("gov.in", "nic.in")


class ResearchProviderError(RuntimeError):
    """Raised when official-source search cannot be completed."""


@dataclass(frozen=True)
class OfficialSource:
    title: str
    url: str
    evidence: str | None


def is_official_url(url: str) -> bool:
    """Allow only Indian government and National Informatics Centre hosts."""

    try:
        parsed = urlparse(url)
    except ValueError:
        return False

    host = (parsed.hostname or "").lower().rstrip(".")
    return bool(
        parsed.scheme == "https"
        and any(host == domain or host.endswith(f".{domain}") for domain in OFFICIAL_DOMAINS)
    )


def search_official_sources(query: str, top_k: int = 5) -> list[OfficialSource]:
    """Search SerpAPI and retain only official Indian government links."""

    if not settings.SERPAPI_API_KEY:
        raise ResearchProviderError("Official research is not configured")

    safe_query = redact_pii(query)
    params = {
        "engine": "google",
        "q": f"{safe_query} site:gov.in OR site:nic.in",
        "api_key": settings.SERPAPI_API_KEY,
        "num": top_k,
        "hl": "en",
        "gl": "in",
    }

    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(SERPAPI_URL, params=params)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise ResearchProviderError from error

    if payload.get("error"):
        raise ResearchProviderError

    sources: list[OfficialSource] = []
    for item in payload.get("organic_results", []):
        url = item.get("link")
        if not isinstance(url, str) or not is_official_url(url):
            continue

        title = item.get("title") or url
        snippet = item.get("snippet")
        sources.append(
            OfficialSource(
                title=str(title),
                url=url,
                evidence=str(snippet) if snippet else None,
            )
        )

        if len(sources) >= top_k:
            break

    return sources
