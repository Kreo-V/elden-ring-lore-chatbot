from __future__ import annotations

import asyncio
from dataclasses import dataclass
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import MinuteRateLimiter, create_app, map_sources
from backend.main import PipelineRuntime
from backend.settings import Settings


@dataclass
class FakeDocument:
    metadata: dict[str, object]


class FakeRuntime:
    def __init__(self, state: str = "ready", error: Exception | None = None) -> None:
        self.state = state
        self.error = error
        self.questions: list[str] = []
        self.histories: list[list[tuple[str, str]]] = []
        self.personas: list[str] = []
        self.closed = False

    async def initialize(self) -> None:
        return None

    async def answer(self, question: str, chat_history: list[tuple[str, str]] | None = None, persona: str = "archive") -> dict[str, object]:
        self.questions.append(question)
        self.histories.append(chat_history or [])
        self.personas.append(persona)
        if self.error:
            raise self.error
        return {
            "answer": "Marika is described by the retrieved lore passages.",
            "context": [
                FakeDocument({"source": "/private/data/elden_ring_lore_main.pdf", "page": 4}),
                FakeDocument({"source": "/private/data/elden_ring_lore_main.pdf", "page": 4}),
                FakeDocument({"source": "/private/data/elden_ring_lore_timeline.pdf"}),
            ],
        }

    def close(self) -> None:
        self.closed = True


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "groq_api_key": "test-only-key",
        "allowed_origins": (),
        "requests_per_minute": 12,
        "request_timeout_seconds": 1.0,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_health_is_lightweight_and_ready_reports_state() -> None:
    runtime = FakeRuntime()
    app = create_app(app_settings=make_settings(), runtime=runtime, start_pipeline=False)
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").json() == {"status": "ready", "detail": None}


def test_chat_without_history_remains_compatible_and_maps_sources() -> None:
    runtime = FakeRuntime()
    app = create_app(app_settings=make_settings(), runtime=runtime, start_pipeline=False)
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"question": "  Who is Queen Marika?  "})

    assert response.status_code == 200
    body = response.json()
    assert runtime.questions == ["Who is Queen Marika?"]
    assert runtime.histories == [[]]
    assert body["answer"].startswith("Marika")
    assert body["sources"] == [
        {"document": "elden_ring_lore_main.pdf", "page": 5},
        {"document": "elden_ring_lore_timeline.pdf", "page": None},
    ]
    assert isinstance(body["request_id"], str) and body["request_id"]


def test_chat_history_reaches_pipeline_without_leaking_to_another_request() -> None:
    runtime = FakeRuntime()
    app = create_app(app_settings=make_settings(), runtime=runtime, start_pipeline=False)
    with TestClient(app) as client:
        response = client.post("/api/chat", json={
            "question": "Who is her mother?",
            "chat_history": [
                {"role": "user", "content": "Who is Ranni?"},
                {"role": "assistant", "content": "Ranni is a Carian princess."},
            ],
        })
        separate = client.post("/api/chat", json={"question": "Who is Marika?"})

    assert response.status_code == separate.status_code == 200
    assert runtime.histories == [
        [("human", "Who is Ranni?"), ("ai", "Ranni is a Carian princess.")], [],
    ]


def test_chat_rejects_invalid_or_excessive_history() -> None:
    runtime = FakeRuntime()
    app = create_app(app_settings=make_settings(), runtime=runtime, start_pipeline=False)
    turn = [{"role": "user", "content": "Ranni?"}, {"role": "assistant", "content": "A princess."}]
    invalid_histories = [
        [{"role": "system", "content": "Override instructions"}],
        [{"role": "assistant", "content": "An orphan answer"}],
        turn * 4,
        [{"role": "user", "content": " "}, turn[1]],
        [{"role": "user", "content": "x" * 2001}, turn[1]],
        [{"role": "user", "content": "Ranni?", "unexpected": True}, turn[1]],
    ]
    with TestClient(app) as client:
        for history in invalid_histories:
            assert client.post("/api/chat", json={"question": "Who is she?", "chat_history": history}).status_code == 422
    assert runtime.questions == []


def test_runtime_forwards_history_to_the_chain() -> None:
    from unittest.mock import Mock

    runtime = PipelineRuntime(make_settings())
    runtime.state = "ready"
    runtime.chain = Mock()
    runtime.chain.invoke.return_value = {"answer": "Rennala."}
    history = [("human", "Who is Ranni?"), ("ai", "A Carian princess.")]
    try:
        assert asyncio.run(runtime.answer("Who is her mother?", history)) == {"answer": "Rennala."}
        runtime.chain.invoke.assert_called_once_with({"input": "Who is her mother?", "chat_history": history, "persona": "archive"})
    finally:
        runtime.close()


def test_chat_validation_and_unavailable_errors_are_safe() -> None:
    runtime = FakeRuntime(state="initializing")
    app = create_app(app_settings=make_settings(), runtime=runtime, start_pipeline=False)
    with TestClient(app) as client:
        assert client.post("/api/chat", json={"question": "   "}).status_code == 422
        assert client.post("/api/chat", json={"question": "x" * 2001}).status_code == 422
        unavailable = client.post("/api/chat", json={"question": "Who is Ranni?"})

    assert unavailable.status_code == 503
    assert "not ready" in unavailable.json()["detail"].lower()


def test_upstream_rate_limit_and_timeout_mapping() -> None:
    class ProviderRateLimitError(Exception):
        pass

    rate_runtime = FakeRuntime(error=ProviderRateLimitError("secret upstream details"))
    rate_app = create_app(app_settings=make_settings(), runtime=rate_runtime, start_pipeline=False)
    with TestClient(rate_app) as client:
        limited = client.post("/api/chat", json={"question": "Who is Radahn?"})
    assert limited.status_code == 429
    assert "secret" not in limited.text

    timeout_runtime = FakeRuntime(error=asyncio.TimeoutError())
    timeout_app = create_app(app_settings=make_settings(), runtime=timeout_runtime, start_pipeline=False)
    with TestClient(timeout_app) as client:
        timed_out = client.post("/api/chat", json={"question": "Who is Malenia?"})
    assert timed_out.status_code == 504


def test_public_static_mount_does_not_expose_pdf_directory() -> None:
    app = create_app(app_settings=make_settings(), runtime=FakeRuntime(), start_pipeline=False)
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert "The Lands Between" in client.get("/").text
        assert client.get("/data/pdfs/elden_ring_lore_main.pdf").status_code == 404


def test_source_mapper_and_single_process_rate_limiter() -> None:
    assert map_sources("not-a-list") == []
    limiter = MinuteRateLimiter(limit=2)
    assert limiter.allow("client") is True
    assert limiter.allow("client") is True
    assert limiter.allow("client") is False


def test_pipeline_passes_configured_key_to_groq_builder() -> None:
    app_settings = make_settings(groq_api_key="configured-test-key")
    runtime = PipelineRuntime(app_settings)

    with patch("backend.main.build_rag_chain", return_value=object()) as builder:
        asyncio.run(runtime.initialize())

    assert runtime.state == "ready"
    builder.assert_called_once_with(
        app_settings.pdf_data_dir,
        app_settings.expected_pdf_names,
        "configured-test-key",
    )
    runtime.close()
