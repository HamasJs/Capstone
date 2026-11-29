import math
import re

import numpy as np
from langsmith import traceable
from rank_bm25 import BM25Okapi

from app.ai.embeddings import Embedder
from app.core.tracing import retrieved_chunk_summary, without_self
from app.rag.index import load_index
from app.rag.models import RetrievedChunk

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def reciprocal_rank_fusion(
    vector_order: list[int], bm25_order: list[int], constant: int = 60
) -> dict[int, float]:
    scores: dict[int, float] = {}
    for ordering in (vector_order, bm25_order):
        for rank, index in enumerate(ordering, start=1):
            scores[index] = scores.get(index, 0.0) + 1 / (constant + rank)
    return scores


def rerank(question: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Transparent reranker: fusion score plus query-term coverage and title matches."""
    query_terms = set(tokenize(question))
    max_fusion = max((candidate.fusion_score for candidate in candidates), default=1.0)
    for candidate in candidates:
        text_terms = set(tokenize(candidate.text))
        title_terms = set(tokenize(candidate.title))
        coverage = len(query_terms & text_terms) / max(len(query_terms), 1)
        title_coverage = len(query_terms & title_terms) / max(len(query_terms), 1)
        normalized_fusion = candidate.fusion_score / max_fusion
        candidate.rerank_score = 0.65 * normalized_fusion + 0.25 * coverage + 0.10 * title_coverage
    return sorted(candidates, key=lambda item: item.rerank_score, reverse=True)


class HybridRetriever:
    def __init__(self, client: Embedder) -> None:
        self.client = client

    @traceable(
        name="rag.hybrid_retrieve",
        run_type="retriever",
        process_inputs=without_self,
        process_outputs=retrieved_chunk_summary,
    )
    async def retrieve(self, question: str, company: str, limit: int = 5) -> list[RetrievedChunk]:
        chunks = [chunk for chunk in load_index(company) if chunk.company == company]
        if not chunks:
            return []

        query_embedding = np.asarray(await self.client.embed_query(question), dtype=np.float32)
        matrix = np.asarray([chunk.embedding for chunk in chunks], dtype=np.float32)
        denominator = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_embedding)
        vector_scores = np.divide(
            matrix @ query_embedding,
            denominator,
            out=np.zeros(len(chunks), dtype=np.float32),
            where=denominator != 0,
        )

        tokenized_corpus = [tokenize(chunk.text) for chunk in chunks]
        bm25_scores = np.asarray(BM25Okapi(tokenized_corpus).get_scores(tokenize(question)))
        candidate_count = min(20, len(chunks))
        vector_order = np.argsort(vector_scores)[::-1][:candidate_count].tolist()
        bm25_order = np.argsort(bm25_scores)[::-1][:candidate_count].tolist()
        fusion_scores = reciprocal_rank_fusion(vector_order, bm25_order)

        candidates = [
            RetrievedChunk(
                **chunks[index].model_dump(),
                vector_score=float(vector_scores[index]),
                bm25_score=float(bm25_scores[index]),
                fusion_score=fusion_score,
            )
            for index, fusion_score in fusion_scores.items()
        ]
        ranked = rerank(question, candidates)[:limit]
        for position, chunk in enumerate(ranked, start=1):
            chunk.source_id = f"S{position}"
            if not math.isfinite(chunk.rerank_score):
                chunk.rerank_score = 0.0
        return ranked
