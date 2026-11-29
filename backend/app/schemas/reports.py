from pydantic import BaseModel, Field, HttpUrl


class ReportSource(BaseModel):
    label: str
    title: str
    url: HttpUrl | None = None


class ReportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=50_000)
    sources: list[ReportSource] = Field(default_factory=list, max_length=100)
