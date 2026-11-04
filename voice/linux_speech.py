"""Linux speech in bounded child processes, releasing model RAM after every clip."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def synthesize_linux(text: str, persona: str, output: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="linux-voice-") as folder:
        directory = Path(folder)
        text_file = directory / "speech.txt"
        text_file.write_text(text, encoding="utf-8")
        source = directory / "source.wav"
        subprocess.run([
            os.environ.get("PIPER_PYTHON", "/opt/piper/bin/python"), "-m", "piper",
            "-m", os.environ.get("PIPER_MODEL", "en_US-lessac-medium"),
            "--data-dir", os.environ.get("PIPER_DATA_DIR", "/opt/piper-models"),
            "-f", str(source), "--input-file", str(text_file),
        ], check=True, timeout=90)
        job = directory / "conversion.json"
        job.write_text(json.dumps({"persona": persona, "source": str(source), "output": str(output)}), encoding="utf-8")
        subprocess.run([sys.executable, str(root / "voice" / "render_linux.py"), str(job)],
                       check=True, timeout=280)
