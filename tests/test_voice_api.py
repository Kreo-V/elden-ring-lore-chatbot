from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from fastapi import FastAPI
from backend.voice_api import router


def test_voice_endpoint_forwards_character_and_returns_wav_without_exposing_models():
    app = FastAPI()
    app.include_router(router)
    original = httpx.AsyncClient
    requests = []
    def worker(request):
        requests.append(request)
        return httpx.Response(200, content=b"RIFFtestWAVE", headers={"content-type": "audio/wav"})
    def client(**kwargs):
        return original(transport=httpx.MockTransport(worker))
    with patch("backend.voice_api.httpx.AsyncClient", side_effect=client), TestClient(app) as browser:
        response = browser.post("/api/voice", json={"persona": "ranni", "text": "Tarnished."})
        assert response.status_code == 200
        assert response.content == b"RIFFtestWAVE"
        assert response.headers["cache-control"] == "no-store"
        assert b'"persona":"ranni"' in requests[0].content
        assert browser.post("/api/voice", json={"persona": "../private", "text": "Hi"}).status_code == 422
        assert browser.post("/api/voice", json={"persona": "melina", "text": " "}).status_code == 422


def test_missing_worker_reports_unavailable():
    app = FastAPI()
    app.include_router(router)
    original = httpx.AsyncClient
    def offline(request):
        raise httpx.ConnectError("offline", request=request)
    with patch("backend.voice_api.httpx.AsyncClient", side_effect=lambda **kw: original(transport=httpx.MockTransport(offline))), TestClient(app) as browser:
        assert browser.get("/api/voices").json()["available"] is False
        assert browser.post("/api/voice", json={"persona": "ranni", "text": "Hello"}).status_code == 503


def test_worker_length_limit_is_an_immediate_validation_error():
    app = FastAPI()
    app.include_router(router)
    original = httpx.AsyncClient
    def limited(request):
        return httpx.Response(422, json={"detail": "private worker path should not be forwarded"})
    with patch("backend.voice_api.httpx.AsyncClient", side_effect=lambda **kw: original(transport=httpx.MockTransport(limited))), TestClient(app) as browser:
        response = browser.post("/api/voice", json={"persona": "ranni", "text": "A longer reply"})
        assert response.status_code == 422
        assert "shorter answer" in response.json()["detail"]
        assert "private worker" not in response.text
