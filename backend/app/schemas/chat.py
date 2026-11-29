from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.schemas.operations import ApprovalRequest


class AgentRoute(StrEnum):
    KNOWLEDGE = "knowledge"
    DATA = "data"
    RESEARCH = "research"
    COMMUNICATION = "communication"
    GENERAL = "general"


class DataTable(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    sql: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10_000)
    conversation_id: UUID = Field(default_factory=uuid4)
    company: str | None = Field(default=None, max_length=100)


class TraceStep(BaseModel):
    node: str
    status: str
    detail: str


class Citation(BaseModel):
    source_id: str
    title: str
    company: str
    source_path: str
    excerpt: str
    score: float


class ExternalSource(BaseModel):
    source_id: str
    title: str
    url: str
    domain: str
    accessed_at: str


class ChatResponse(BaseModel):
    conversation_id: UUID
    route: AgentRoute
    answer: str
    requires_approval: bool = False
    citations: list[Citation] = Field(default_factory=list)
    external_sources: list[ExternalSource] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    approval: ApprovalRequest | None = None
    data: DataTable | None = None
