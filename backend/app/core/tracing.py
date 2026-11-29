import os
from typing import Any

from app.core.config import Settings


def configure_langsmith(settings: Settings) -> bool:
    enabled = bool(
        settings.langsmith_api_key
        and settings.langsmith_tracing
        and settings.app_env.lower() != "test"
    )
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_TRACING"] = str(enabled).lower()
    os.environ["LANGSMITH_TRACING_V2"] = str(enabled).lower()
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    return enabled


def without_self(inputs: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in inputs.items() if key != "self"}


def retrieved_chunk_summary(output: Any) -> list[dict[str, Any]]:
    return [
        {
            "source_id": chunk.source_id,
            "title": chunk.title,
            "company": chunk.company,
            "source_path": chunk.source_path,
            "vector_score": chunk.vector_score,
            "bm25_score": chunk.bm25_score,
            "fusion_score": chunk.fusion_score,
            "rerank_score": chunk.rerank_score,
            "excerpt": chunk.text[:500],
        }
        for chunk in output
    ]
