from langsmith import traceable
from pydantic import BaseModel, Field

from app.ai.provider import GenerationClient
from app.core.tracing import without_self
from app.tools.database import BUSINESS_SCHEMA, execute_read_only_sql


class DataAnalysis(BaseModel):
    answer: str
    sql: str
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, object]] = Field(default_factory=list)


class DataAnalystService:
    def __init__(self, client: GenerationClient) -> None:
        self.client = client

    @traceable(name="data.analyze", run_type="chain", process_inputs=without_self)
    async def analyze(self, question: str) -> DataAnalysis:
        generated = await self.client.generate_sql(question, BUSINESS_SCHEMA)
        rows = execute_read_only_sql(generated.sql)
        columns = list(rows[0]) if rows else []
        count = len(rows)
        answer = generated.explanation.strip()
        if not answer:
            answer = f"The read-only analysis returned {count} row{'s' if count != 1 else ''}."
        return DataAnalysis(answer=answer, sql=generated.sql, columns=columns, rows=rows)
