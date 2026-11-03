from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Protocol

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.rag_pipeline import build_rag_chain
from backend.personas import present_character_answer
from backend.schemas import ChatRequest, ChatResponse, HealthResponse, ReadyResponse, RetrievedSource
from backend.settings import PROJECT_ROOT, Settings, settings
from backend.voice_api import router as voice_router


LOGGER = logging.getLogger("elden_ring_rag")
FRONTEND_DIR = PROJECT_ROOT / "frontend"


class Invokable(Protocol):
    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]: ...


class PipelineRuntime:
    def __init__(self, app_settings: Settings) -> None:
        self.settings = app_settings
        self.state = "starting"
        self.chain: Invokable | None = None
        self.failure_category: str | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rag-pipeline")
        self._init_lock = asyncio.Lock()

    async def initialize(self) -> None:
        async with self._init_lock:
            if self.state in {"ready", "initializing"}:
                return
            self.state = "initializing"
            started = time.monotonic()
            try:
                if not self.settings.groq_api_key:
                    raise RuntimeError("GROQ_API_KEY is not configured.")
                loop = asyncio.get_running_loop()
                self.chain = await loop.run_in_executor(
                    self._executor,
                    build_rag_chain,
                    self.settings.pdf_data_dir,
                    self.settings.expected_pdf_names,
                    self.settings.groq_api_key,
                )
            except Exception as exc:  # initialization details belong in server logs only
                self.chain = None
                self.state = "failed"
                self.failure_category = type(exc).__name__
                LOGGER.exception("RAG initialization failed category=%s", self.failure_category)
                return
            self.state = "ready"
            self.failure_category = None
            LOGGER.info("RAG initialization complete duration_ms=%d", int((time.monotonic() - started) * 1000))

    async def answer(self, question: str, chat_history: list[tuple[str, str]] | None = None, persona: str = "archive") -> dict[str, Any]:
        if self.state != "ready" or self.chain is None:
            raise RuntimeError("Pipeline is not ready.")

        loop = asyncio.get_running_loop()
        def generate() -> dict[str, Any]:
            result = self.chain.invoke({"input": question, "chat_history": chat_history or [], "persona": persona})
            if persona != "archive" and isinstance(result.get("answer"), str):
                result = {**result, "answer": present_character_answer(result["answer"], persona, self.settings.groq_api_key or "")}
            return result

        future = loop.run_in_executor(self._executor, generate)
        return await asyncio.wait_for(
            asyncio.shield(future),
            timeout=self.settings.request_timeout_seconds,
        )

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


class MinuteRateLimiter:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        window = self._requests[key]
        while window and now - window[0] >= 60:
            window.popleft()
        if len(window) >= self.limit:
            return False
        window.append(now)
        return True


def map_sources(context: object) -> list[RetrievedSource]:
    if not isinstance(context, list):
        return []

    sources: list[RetrievedSource] = []
    seen: set[tuple[str, int | None]] = set()
    for document in context:
        metadata = getattr(document, "metadata", None)
        if not isinstance(metadata, dict):
            continue

        source_value = metadata.get("source")
        document_name = Path(str(source_value)).name if source_value else "Unknown document"
        raw_page = metadata.get("page")
        page = raw_page + 1 if isinstance(raw_page, int) and raw_page >= 0 else None
        key = (document_name, page)
        if key not in seen:
            seen.add(key)
            sources.append(RetrievedSource(document=document_name, page=page))
    return sources


def classify_upstream_error(exc: Exception) -> tuple[int, str]:
    category = type(exc).__name__.lower()
    if "ratelimit" in category or "rate_limit" in category:
        return status.HTTP_429_TOO_MANY_REQUESTS, "The model provider rate limit was reached."
    if "timeout" in category:
        return status.HTTP_504_GATEWAY_TIMEOUT, "The model provider response timed out."
    return status.HTTP_502_BAD_GATEWAY, "The model provider could not complete the answer."


def create_app(
    *,
    app_settings: Settings = settings,
    runtime: PipelineRuntime | None = None,
    start_pipeline: bool = True,
) -> FastAPI:
    pipeline = runtime or PipelineRuntime(app_settings)
    limiter = MinuteRateLimiter(app_settings.requests_per_minute)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(pipeline.initialize()) if start_pipeline else None
        yield
        if task and not task.done():
            task.cancel()
        pipeline.close()

    app = FastAPI(
        title="The Lands Between - Lore Archives",
        description="A thin HTTP wrapper around the original Elden Ring RAG pipeline.",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.pipeline = pipeline
    app.include_router(voice_router)

    if app_settings.allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(app_settings.allowed_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "Accept"],
        )

    @app.middleware("http")
    async def security_and_size_headers(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > app_settings.max_request_bytes:
                    return JSONResponse(status_code=413, content={"detail": "Request body is too large."})
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header."})

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'self'; frame-ancestors 'none'; "
            "img-src 'self' data:; media-src 'self' blob:; object-src 'none'; script-src 'self'; style-src 'self'"
        )
        return response

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/ready", response_model=ReadyResponse)
    async def ready() -> ReadyResponse:
        if pipeline.state == "ready":
            return ReadyResponse(status="ready")
        if pipeline.state == "failed":
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"status": "failed", "detail": "The lore archive could not be initialized."},
            )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": pipeline.state, "detail": "The lore archive is still initializing."},
        )

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
        request_id = str(uuid.uuid4())
        client_key = request.client.host if request.client else "unknown"
        if not limiter.allow(client_key):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many questions. Please wait before trying again.",
            )
        if pipeline.state != "ready":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The lore archive is not ready.",
            )

        started = time.monotonic()
        try:
            history = [
                ("human" if message.role == "user" else "ai", message.content)
                for message in payload.chat_history
            ]
            result = await pipeline.answer(payload.question, history, payload.persona)
        except asyncio.TimeoutError as exc:
            LOGGER.warning("request_id=%s category=timeout", request_id)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="The answer timed out.",
            ) from exc
        except RuntimeError as exc:
            LOGGER.warning("request_id=%s category=unavailable", request_id)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The lore archive is not ready.",
            ) from exc
        except Exception as exc:
            error_status, safe_detail = classify_upstream_error(exc)
            LOGGER.warning("request_id=%s category=%s", request_id, type(exc).__name__)
            raise HTTPException(status_code=error_status, detail=safe_detail) from exc

        answer = result.get("answer") if isinstance(result, dict) else None
        if not isinstance(answer, str):
            LOGGER.warning("request_id=%s category=invalid_upstream_response", request_id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The model provider returned an invalid answer.",
            )

        duration_ms = int((time.monotonic() - started) * 1000)
        LOGGER.info("request_id=%s duration_ms=%d status=ok", request_id, duration_ms)
        return ChatResponse(
            answer=answer,
            sources=map_sources(result.get("context")),
            request_id=request_id,
        )

    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
    return app


app = create_app()
