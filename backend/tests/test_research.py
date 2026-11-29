import pytest

from app.research.service import is_authoritative_source
from app.schemas.chat import AgentRoute
from app.tools.web_search import TavilySearchTool
from app.workflows.supervisor import classify_intent


def test_research_request_routes_to_research_agent() -> None:
    result = classify_intent(
        {
            "message": "Compare our security policy with latest AWS recommendations",
            "company": "Velvera Technologies",
        }
    )
    assert result["route"] == AgentRoute.RESEARCH


def test_authoritative_source_filter_accepts_primary_sources() -> None:
    assert is_authoritative_source(
        "AWS Security Best Practices", "docs.aws.amazon.com", "https://docs.aws.amazon.com/"
    )
    assert is_authoritative_source(
        "NIST Cybersecurity Framework", "nist.gov", "https://www.nist.gov/cyberframework"
    )


def test_authoritative_source_filter_rejects_untrusted_blog() -> None:
    assert not is_authoritative_source(
        "Ten easy cloud security tips", "random-blog.example", "https://random-blog.example/tips"
    )


class FakeTavilyClient:
    async def search(self, **kwargs: object) -> dict[str, object]:
        assert kwargs["search_depth"] == "basic"
        assert "docs.aws.amazon.com" in kwargs["include_domains"]
        return {
            "results": [
                {
                    "title": "AWS security guidance",
                    "url": "https://docs.aws.amazon.com/security/guide.html",
                    "content": "Use least privilege and review access continuously.",
                    "score": 0.91,
                },
                {
                    "title": "Low relevance",
                    "url": "https://docs.aws.amazon.com/unrelated.html",
                    "content": "Unrelated.",
                    "score": 0.2,
                },
            ]
        }


@pytest.mark.asyncio
async def test_tavily_tool_filters_low_relevance_results() -> None:
    tool = object.__new__(TavilySearchTool)
    tool.client = FakeTavilyClient()
    results = await tool.search("latest AWS security recommendations")
    assert len(results) == 1
    assert results[0].domain == "docs.aws.amazon.com"
