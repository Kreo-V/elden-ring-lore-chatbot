from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

router = APIRouter()
WORKER = "http://127.0.0.1:8010"


class VoiceRequest(BaseModel):
    persona: Literal["ranni", "melina"]
    text: str = Field(min_length=1, max_length=2000)


@router.get("/api/voices")
async def voices():
    try:
        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            response = await client.get(WORKER + "/health")
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError):
        return {"available": False, "voices": [], "detail": "Character voice engine is offline. Check the voice worker on this server."}


@router.post("/api/voice")
async def voice(payload: VoiceRequest):
    if not payload.text.strip():
        raise HTTPException(422, "Text is required.")
    try:
        async with httpx.AsyncClient(timeout=320, trust_env=False) as client:
            response = await client.post(WORKER + "/synthesize", json=payload.model_dump())
        if response.status_code == 429:
            raise HTTPException(429, "Another voice is being generated. Try again shortly.")
        if response.status_code == 422:
            raise HTTPException(422, "Voice generation supports short replies on this server. Please ask for a shorter answer.")
        if response.status_code != 200 or not response.headers.get("content-type", "").startswith("audio/wav"):
            raise HTTPException(503, "Character voice is unavailable. Check the local voice server log.")
        return Response(response.content, media_type="audio/wav", headers={"Cache-Control": "no-store"})
    except httpx.TimeoutException:
        raise HTTPException(504, "Voice generation took too long. Try a shorter reply.")
    except httpx.HTTPError:
        raise HTTPException(503, "Character voice engine is offline. Check the voice worker and try again.")
