from datetime import date

from langsmith import traceable

from app.ai.embeddings import Embedder
from app.ai.provider import GenerationClient
from app.core.tracing import without_self
from app.rag.retriever import HybridRetriever
from app.rag.service import build_context
from app.research.models import ResearchResult, WebSource
from app.tools.web_search import SearchResult, TavilySearchTool

TRUSTED_SOURCE_MARKERS = (
    "amazon",
    "aws",
    "cisa",
    "cloud.google",
    "enisa",
    "iso.org",
    "learn.microsoft",
    "nist",
    ".edu",
    ".gov",
)


def is_authoritative_source(title: str, domain: str, url: str) -> bool:
    identity = f"{title} {domain} {url}".lower()
    return any(marker in identity for marker in TRUSTED_SOURCE_MARKERS)


class ResearchService:
    def __init__(
        self, client: GenerationClient, embedder: Embedder, search_tool: TavilySearchTool
    ) -> None:
        self.client = client
        self.retriever = HybridRetriever(embedder)
        self.search_tool = search_tool

    @traceable(name="research.compare", run_type="chain", process_inputs=without_self)
    async def compare(self, question: str, company: str) -> ResearchResult:
        internal_chunks = await self.retriever.retrieve(question, company)
        if not internal_chunks:
            return ResearchResult(
                answer=f"I couldn't find relevant internal evidence for {company}.",
                sufficient_evidence=False,
            )

        search_results = await self.search_tool.search(question)
        if not search_results:
            return ResearchResult(
                answer="Tavily found no sufficiently relevant authoritative web sources.",
                sufficient_evidence=False,
                internal_chunks=internal_chunks,
            )

        external_context = build_web_context(search_results)
        generated = await self.client.research(
            question, build_context(internal_chunks), external_context
        )
        cited_internal_ids = set(generated.cited_internal_source_ids)
        cited_web_ids = set(generated.cited_web_source_ids)
        cited_internal = [
            chunk for chunk in internal_chunks if chunk.source_id in cited_internal_ids
        ]
        web_sources = [
            WebSource(
                source_id=source_id,
                title=source.title,
                url=source.url,
                domain=source.domain,
                accessed_at=date.today().isoformat(),
            )
            for position, source in enumerate(search_results, start=1)
            if (source_id := f"W{position}") in cited_web_ids
            and is_authoritative_source(source.title, source.domain, source.url)
        ]
        return ResearchResult(
            answer=generated.answer,
            sufficient_evidence=generated.sufficient_evidence
            and bool(cited_internal and web_sources),
            internal_chunks=cited_internal,
            web_sources=web_sources,
        )


def build_web_context(results: list[SearchResult]) -> str:
    return "\n\n".join(
        f"[W{position}] {result.title}\nURL: {result.url}\n{result.content}"
        for position, result in enumerate(results, start=1)
    )
