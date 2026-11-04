"""Private character speech worker: Windows Zira or Linux Piper, followed by RVC."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from voice.preview import speech_preview, fade_out_wav
ENGINE = ROOT / ".voice-engine"
CACHE = ROOT / "data" / "voice-cache"
MODEL_DIR = ROOT / "data" / "voices"
MAX_TEXT = max(1, min(2000, int(os.environ.get("VOICE_MAX_TEXT", "2000" if os.name == "nt" else "1000"))))
sys.path.insert(0, str(ENGINE))
os.chdir(ENGINE)
os.environ["PATH"] = str(ROOT / ".voice-bin") + os.pathsep + os.environ["PATH"]

app = FastAPI(docs_url=None, redoc_url=None)
lock = threading.Lock()
converters = {}
config = None


class SpeechRequest(BaseModel):
    persona: Literal["ranni", "melina"]
    text: str = Field(min_length=1, max_length=2000)


@app.get("/health")
def health():
    return {"available": all((MODEL_DIR / name / "model.pth").is_file() and
                             (MODEL_DIR / name / "model.index").is_file()
                             for name in ("ranni", "melina")),
            "voices": ["ranni", "melina"], "engine": "RVC v2", "device": "cpu",
            "max_text_characters": MAX_TEXT, "max_audio_seconds": 0 if os.name == "nt" else float(os.environ.get("VOICE_MAX_SECONDS", "4")),
            "base_speech": "Zira" if os.name == "nt" else "Piper"}


@app.post("/synthesize")
def synthesize(request: SpeechRequest):
    global config
    if not request.text.strip():
        raise HTTPException(422, "Text is required.")
    preview, _ = speech_preview(request.text, MAX_TEXT)
    request = request.model_copy(update={"text": preview})
    source_engine = "zira-fade-v2" if os.name == "nt" else "piper-lessac-1.8.0-preview-fade-v3"
    key = hashlib.sha256((source_engine + ":" + request.persona + ":" + request.text).encode()).hexdigest()
    CACHE.mkdir(parents=True, exist_ok=True)
    output = CACHE / (key + ".wav")
    if output.is_file():
        return FileResponse(output, media_type="audio/wav")
    if not lock.acquire(blocking=False):
        raise HTTPException(429, "Another character voice is being generated. Try again shortly.")
    try:
        # Keep only a bounded number of generated clips on this computer.
        for old in sorted(CACHE.glob("*.wav"), key=lambda path: path.stat().st_mtime)[:-49]:
            old.unlink(missing_ok=True)
        if os.name != "nt":
            from voice.linux_speech import synthesize_linux
            synthesize_linux(request.text, request.persona, output)
            if not output.is_file() or output.stat().st_size < 100:
                raise RuntimeError("Voice conversion produced no audio.")
            fade_out_wav(output, max_seconds=float(os.environ.get("VOICE_MAX_SECONDS", "4")))
            return FileResponse(output, media_type="audio/wav")
        import torch
        torch.set_num_threads(4)
        from rvc import Config, RVClass
        if config is None:
            config = Config(cpu_mode=True, is_half=False, embedder_model="contentvec_base", f0_method="rmvpe", log_level="warning")
        if config.hubert_model is None or config.rmvpe_model is None:
            config = None
            raise RuntimeError("Voice feature models could not be loaded.")
        if request.persona not in converters:
            converters[request.persona] = RVClass(config=config, pth_path=str(MODEL_DIR / request.persona / "model.pth"))
        with tempfile.TemporaryDirectory(prefix="character-voice-") as directory:
            source = Path(directory) / "source.wav"
            job = Path(directory) / "speech.json"
            job.write_text(json.dumps({"text": request.text, "output": str(source)}, ensure_ascii=False), encoding="utf-8")
            subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(ROOT / "voice" / "speak.ps1"), "-RequestFile", str(job)],
                           check=True, timeout=90, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            converters[request.persona].convert(input_path=str(source), output_path=str(output),
                index_path=str(MODEL_DIR / request.persona / "model.index"), pitch=0, index_rate=.65, protect=.33)
        if not output.is_file() or output.stat().st_size < 100:
            raise RuntimeError("Voice conversion produced no audio.")
        fade_out_wav(output)
        return FileResponse(output, media_type="audio/wav")
    except Exception:
        import logging
        logging.exception("Character voice generation failed")
        output.unlink(missing_ok=True)
        raise HTTPException(503, "Character voice generation failed. Check the local voice server log.")
    finally:
        lock.release()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8010, workers=1)
