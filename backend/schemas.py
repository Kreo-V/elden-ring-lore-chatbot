from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.rag_pipeline import PRODUCTION
from backend.personas import Persona


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2_000)

    @field_validator("content")
    @classmethod
    def require_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("History messages must contain text.")
        return value.strip()


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=2_000)
    persona: Persona = "archive"
    chat_history: list[ChatMessage] = Field(default_factory=list, max_length=PRODUCTION.history_message_limit)

    @field_validator("chat_history")
    @classmethod
    def require_completed_turns(cls, messages: list[ChatMessage]) -> list[ChatMessage]:
        if len(messages) % 2 or any(
            message.role != ("user" if index % 2 == 0 else "assistant")
            for index, message in enumerate(messages)
        ):
            raise ValueError("History must contain completed user/assistant turns.")
        return messages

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
