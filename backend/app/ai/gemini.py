import asyncio
from functools import lru_cache

from google import genai
from google.genai import errors, types
from langsmith import traceable
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.core.tracing import without_self


class ModelConfigurationError(RuntimeError):
    """Raised when a required model setting is missing."""


class ModelProviderError(RuntimeError):
    """Raised when Gemini cannot complete a model request."""


class GeneratedAnswer(BaseModel):
    answer: str
    sufficient_evidence: bool
    cited_source_ids: list[str] = Field(default_factory=list)


class GeneratedResearch(BaseModel):
    answer: str
    sufficient_evidence: bool
    cited_internal_source_ids: list[str] = Field(default_factory=list)
    cited_web_source_ids: list[str] = Field(default_factory=list)


class GeneratedSQL(BaseModel):
    sql: str
    explanation: str


class GeminiClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ModelConfigurationError("GEMINI_API_KEY is not configured")
        self.settings = settings
        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=20_000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            return await asyncio.to_thread(self._embed, texts, "RETRIEVAL_DOCUMENT")
        except errors.APIError as error:
            raise ModelProviderError(f"Gemini embedding request failed: {error.code}") from error

    async def embed_query(self, text: str) -> list[float]:
        try:
            embeddings = await asyncio.to_thread(self._embed, [text], "RETRIEVAL_QUERY")
        except errors.APIError as error:
            raise ModelProviderError(f"Gemini embedding request failed: {error.code}") from error
        return embeddings[0]

    def _embed(self, texts: list[str], task_type: str) -> list[list[float]]:
        result = self.client.models.embed_content(
            model=self.settings.gemini_embedding_model,
            contents=texts,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=self.settings.gemini_embedding_dimensions,
            ),
        )
        return [embedding.values for embedding in result.embeddings or []]

    @traceable(name="gemini.answer", run_type="llm", process_inputs=without_self)
    async def answer(self, question: str, context: str) -> GeneratedAnswer:
        try:
            return await asyncio.to_thread(self._answer, question, context)
        except (errors.APIError, ValueError) as error:
            code = getattr(error, "code", "invalid-response")
            raise ModelProviderError(f"Gemini generation request failed: {code}") from error

    def _answer(self, question: str, context: str) -> GeneratedAnswer:
        prompt = f"""Answer the question using only the supplied internal sources.

Rules:
- If the sources do not contain enough evidence, say so clearly and set sufficient_evidence false.
- Never use outside knowledge.
- Cite supporting sources inline using their IDs, for example [S1].
- Only include IDs that appear in the supplied sources.
- Answer directly and minimally: use 2-4 short sentences or at most 5 brief steps.

QUESTION:
{question}

SOURCES:
{context}
"""
        response = self.client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneratedAnswer,
                max_output_tokens=2_048,
            ),
        )
        if response.parsed:
            return GeneratedAnswer.model_validate(response.parsed)
        return GeneratedAnswer.model_validate_json(response.text or "{}")

    @traceable(name="gemini.research", run_type="llm", process_inputs=without_self)
    async def research(
        self, question: str, internal_context: str, external_context: str
    ) -> GeneratedResearch:
        try:
            return await asyncio.to_thread(
                self._research, question, internal_context, external_context
            )
        except (errors.APIError, ValueError) as error:
            code = getattr(error, "code", "invalid-response")
            raise ModelProviderError(f"Gemini research request failed: {code}") from error

    def _research(
        self, question: str, internal_context: str, external_context: str
    ) -> GeneratedResearch:
        prompt = f"""Compare the supplied internal evidence with current external guidance.

Rules:
- Use only the supplied evidence. Do not search or use outside knowledge.
- Cite internal evidence inline with its supplied [S#] ID.
- Cite external evidence inline with its supplied [W#] ID.
- Clearly distinguish internal evidence, external guidance, gaps, and recommendations.
- Label inferences explicitly. If evidence is missing, say so.
- Do not claim the internal company complies with a standard unless the evidence proves it.
- Keep the response compact: give the key finding, important gaps, and brief recommendations.

QUESTION:
{question}

INTERNAL EVIDENCE:
{internal_context}

AUTHORITATIVE WEB EVIDENCE FROM TAVILY:
{external_context}
"""
        response = self.client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneratedResearch,
                max_output_tokens=4_096,
            ),
        )
        if response.parsed:
            return GeneratedResearch.model_validate(response.parsed)
        return GeneratedResearch.model_validate_json(response.text or "{}")

    @traceable(name="gemini.generate_sql", run_type="llm", process_inputs=without_self)
    async def generate_sql(self, question: str, schema: str) -> GeneratedSQL:
        try:
            return await asyncio.to_thread(self._generate_sql, question, schema)
        except (errors.APIError, ValueError) as error:
            code = getattr(error, "code", "invalid-response")
            raise ModelProviderError(f"Gemini SQL generation failed: {code}") from error

    def _generate_sql(self, question: str, schema: str) -> GeneratedSQL:
        prompt = f"""Translate the business question into one safe PostgreSQL SELECT query.

Rules:
- Use only tables and columns in the supplied schema.
- Produce exactly one SELECT statement. CTEs, mutations, comments, and semicolons are forbidden.
- Never expose credentials or system catalogues.
- Select only columns needed to answer the question.
- Limit non-aggregate results to at most 100 rows.
- Keep the explanation to one short sentence.

SCHEMA:
{schema}

QUESTION:
{question}
"""
        response = self.client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=GeneratedSQL,
                max_output_tokens=1_024,
            ),
        )
        if response.parsed:
            return GeneratedSQL.model_validate(response.parsed)
        return GeneratedSQL.model_validate_json(response.text or "{}")


@lru_cache
def get_gemini_client() -> GeminiClient:
    return GeminiClient(get_settings())
