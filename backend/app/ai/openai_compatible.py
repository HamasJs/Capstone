import json

import httpx
from langsmith import traceable

from app.ai.gemini import GeneratedAnswer, GeneratedResearch, GeneratedSQL
from app.core.config import Settings
from app.core.tracing import without_self


class OpenAICompatibleClient:
    """Small Responses/Chat-compatible client for OpenAI-style JSON APIs."""

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        self.settings = settings

    @traceable(name="openai_compatible.completion", run_type="llm", process_inputs=without_self)
    async def _json_completion(self, prompt: str) -> dict[str, object]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                json={
                    "model": self.settings.openai_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
            )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)

    async def answer(self, question: str, context: str) -> GeneratedAnswer:
        payload = await self._json_completion(
            "Answer using only the sources. Return JSON with answer, sufficient_evidence, "
            "and cited_source_ids. Cite [S#] inline. Answer directly in 2-4 short sentences "
            f"or at most 5 brief steps.\nQuestion: {question}\nSources:\n{context}"
        )
        return GeneratedAnswer.model_validate(payload)

    async def research(
        self, question: str, internal_context: str, external_context: str
    ) -> GeneratedResearch:
        payload = await self._json_completion(
            "Compare the evidence and return JSON with answer, sufficient_evidence, "
            "cited_internal_source_ids, and cited_web_source_ids. Cite [S#] and [W#] inline. "
            "Keep the answer compact: key finding, important gaps, and brief recommendations.\n"
            f"Question: {question}\nInternal:\n{internal_context}\nExternal:\n{external_context}"
        )
        return GeneratedResearch.model_validate(payload)

    async def generate_sql(self, question: str, schema: str) -> GeneratedSQL:
        payload = await self._json_completion(
            "Return JSON with sql and explanation. SQL must be exactly one PostgreSQL SELECT, "
            "use only the schema, contain no comments or semicolon, limit detail rows to 100, "
            "and keep the explanation to one short sentence."
            f"\nSchema:\n{schema}\nQuestion: {question}"
        )
        return GeneratedSQL.model_validate(payload)
