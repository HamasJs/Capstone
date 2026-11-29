import json
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.rag.models import DocumentChunk


class IndexNotFoundError(RuntimeError):
    """Raised when a company has not been ingested."""


def company_slug(company: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    if not slug:
        raise ValueError("Company must contain at least one letter or number")
    return slug


def index_file(company: str) -> Path:
    return get_settings().rag_index_path / f"{company_slug(company)}.json"


def save_index(company: str, chunks: list[DocumentChunk]) -> Path:
    path = index_file(company)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "company": company,
        "chunk_count": len(chunks),
        "chunks": [chunk.model_dump() for chunk in chunks],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    load_index.cache_clear()
    return path


@lru_cache(maxsize=16)
def load_index(company: str) -> list[DocumentChunk]:
    path = index_file(company)
    if not path.exists():
        raise IndexNotFoundError(
            f"No knowledge index exists for {company}. Run the ingestion command first."
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [DocumentChunk.model_validate(chunk) for chunk in payload["chunks"]]
