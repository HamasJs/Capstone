from pydantic import BaseModel, Field

from app.rag.models import RetrievedChunk


class WebSource(BaseModel):
    source_id: str
    title: str
    url: str
    domain: str
    accessed_at: str


class ResearchResult(BaseModel):
    answer: str
    sufficient_evidence: bool
    internal_chunks: list[RetrievedChunk] = Field(default_factory=list)
    web_sources: list[WebSource] = Field(default_factory=list)
