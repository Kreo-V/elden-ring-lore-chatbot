from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=2_000)

    @field_validator("question")
    @classmethod
    def require_non_whitespace(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("Question must contain non-whitespace text.")
        return question


class RetrievedSource(BaseModel):
    document: str
    page: int | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[RetrievedSource]
    request_id: str


class HealthResponse(BaseModel):
    status: str


class ReadyResponse(BaseModel):
    status: str
    detail: str | None = None
