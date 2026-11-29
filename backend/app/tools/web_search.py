from functools import lru_cache
from urllib.parse import urlparse

from langsmith import traceable
from pydantic import BaseModel
from tavily import AsyncTavilyClient

from app.core.config import Settings, get_settings
from app.core.tracing import without_self

AUTHORITATIVE_DOMAINS = [
    "aws.amazon.com",
    "docs.aws.amazon.com",
    "nist.gov",
    "cisa.gov",
    "enisa.europa.eu",
    "iso.org",
    "cloud.google.com",
    "learn.microsoft.com",
]


class TavilyConfigurationError(RuntimeError):
    """Raised when Tavily is not configured."""


class TavilySearchError(RuntimeError):
    """Raised when Tavily cannot complete a search."""


class SearchResult(BaseModel):
    title: str
    url: str
    domain: str
    content: str
    score: float


class TavilySearchTool:
    def __init__(self, settings: Settings) -> None:
        if not settings.tavily_api_key:
            raise TavilyConfigurationError(
                "TAVILY_API_KEY is not configured. Add it to .env and restart the backend."
            )
        self.client = AsyncTavilyClient(api_key=settings.tavily_api_key)

    @traceable(name="tool.tavily_search", run_type="tool", process_inputs=without_self)
    async def search(self, query: str) -> list[SearchResult]:
        try:
            response = await self.client.search(
                query=query,
                topic="general",
                search_depth="basic",
                max_results=6,
                include_answer=False,
                include_raw_content=False,
                include_domains=AUTHORITATIVE_DOMAINS,
            )
        except Exception as error:
            raise TavilySearchError("Tavily search request failed") from error

        results: list[SearchResult] = []
        for item in response.get("results", []):
            score = float(item.get("score", 0))
            if score < 0.5 or not item.get("url"):
                continue
            url = str(item["url"])
            results.append(
                SearchResult(
                    title=str(item.get("title") or "External source"),
                    url=url,
                    domain=urlparse(url).netloc,
                    content=str(item.get("content") or "")[:2_000],
                    score=score,
                )
            )
        return results


@lru_cache
def get_tavily_search_tool() -> TavilySearchTool:
    return TavilySearchTool(get_settings())
