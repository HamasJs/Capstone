from typing import Protocol

from app.ai.gemini import GeneratedAnswer, GeneratedResearch, GeneratedSQL, get_gemini_client
from app.ai.openai_compatible import OpenAICompatibleClient
from app.core.config import get_settings


class GenerationClient(Protocol):
    async def answer(self, question: str, context: str) -> GeneratedAnswer: ...

    async def research(
        self, question: str, internal_context: str, external_context: str
    ) -> GeneratedResearch: ...

    async def generate_sql(self, question: str, schema: str) -> GeneratedSQL: ...


def get_generation_client() -> GenerationClient:
    settings = get_settings()
    if settings.ai_provider == "gemini":
        return get_gemini_client()
    if settings.ai_provider == "openai":
        return OpenAICompatibleClient(settings)
    raise ValueError(f"Unsupported AI_PROVIDER: {settings.ai_provider}")
