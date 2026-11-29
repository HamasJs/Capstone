from pydantic import BaseModel, Field


class PreferenceCreate(BaseModel):
    value: str = Field(min_length=1, max_length=500)


class PreferenceItem(BaseModel):
    key: str
    value: str
    created_at: str


class PreferenceList(BaseModel):
    preferences: list[PreferenceItem]
