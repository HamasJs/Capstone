from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    chunk_id: str
    company: str
    title: str
    source_path: str
    text: str
    embedding: list[float] = Field(default_factory=list)


class RetrievedChunk(DocumentChunk):
    source_id: str = ""
    vector_score: float = 0.0
    bm25_score: float = 0.0
    fusion_score: float = 0.0
    rerank_score: float = 0.0


class KnowledgeResult(BaseModel):
    answer: str
    sufficient_evidence: bool
    chunks: list[RetrievedChunk] = Field(default_factory=list)
