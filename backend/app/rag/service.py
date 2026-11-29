from langsmith import traceable

from app.ai.embeddings import Embedder
from app.ai.provider import GenerationClient
from app.core.tracing import without_self
from app.rag.models import KnowledgeResult, RetrievedChunk
from app.rag.retriever import HybridRetriever


def build_context(chunks: list[RetrievedChunk]) -> str:
    return "\n\n".join(
        f"[{chunk.source_id}] {chunk.title}\nSource: {chunk.source_path}\n{chunk.text}"
        for chunk in chunks
    )


class KnowledgeService:
    def __init__(self, client: GenerationClient, embedder: Embedder) -> None:
        self.client = client
        self.retriever = HybridRetriever(embedder)

    @traceable(name="rag.answer", run_type="chain", process_inputs=without_self)
    async def answer(self, question: str, company: str) -> KnowledgeResult:
        chunks = await self.retriever.retrieve(question, company)
        if not chunks:
            return KnowledgeResult(
                answer=f"I couldn't find relevant information in the {company} knowledge base.",
                sufficient_evidence=False,
            )

        generated = await self.client.answer(question, build_context(chunks))
        valid_ids = {chunk.source_id for chunk in chunks}
        cited_ids = set(generated.cited_source_ids) & valid_ids
        cited_chunks = [chunk for chunk in chunks if chunk.source_id in cited_ids]
        if not generated.sufficient_evidence or not cited_chunks:
            return KnowledgeResult(
                answer=(
                    f"I couldn't find enough evidence in the {company} documents "
                    "to answer that question."
                ),
                sufficient_evidence=False,
            )
        return KnowledgeResult(
            answer=generated.answer,
            sufficient_evidence=True,
            chunks=cited_chunks,
        )
