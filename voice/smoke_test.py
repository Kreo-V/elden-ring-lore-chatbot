"""Exercise both voices through the web API and validate real, non-silent WAVs."""
import argparse
import array
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen
import wave


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost")
    parser.add_argument("--output", type=Path, default=Path("data/voice-smoke"))
    parser.add_argument("--persona", choices=["ranni", "melina"])
    parser.add_argument("--paragraph", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    results = []
    for persona, text in (
        ("ranni", "Thou art welcome, Tarnished. Let us consult the archives."),
        ("melina", "Welcome, Tarnished. Let us consider what is known."),
    ):
        if args.persona and persona != args.persona:
            continue
        if args.paragraph:
            text = ("Welcome, Tarnished. The archives can guide your questions about the Lands Between. "
                    "Ask about a character, event, or faction, and consider the retrieved pages alongside "
                    "each explanation. Some passages describe theories, so uncertainty should remain clear. "
                    "Let us take the questions one at a time and consider what the sources actually support.")
        started = time.monotonic()
        request = Request(args.url.rstrip("/") + "/api/voice",
                          data=json.dumps({"persona": persona, "text": text}).encode(),
                          headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(request, timeout=300) as response:
            if not response.headers.get("Content-Type", "").startswith("audio/wav"):
                raise RuntimeError("Expected WAV response")
            output = args.output / (persona + "-smoke.wav")
            output.write_bytes(response.read())
        with wave.open(str(output)) as audio:
            duration = audio.getnframes() / audio.getframerate()
            if audio.getsampwidth() != 2 or duration < .1:
                raise RuntimeError("Invalid audio format or duration")
            samples = array.array("h", audio.readframes(audio.getnframes()))
            peak = max(abs(sample) for sample in samples)
            if peak < 100:
                raise RuntimeError("Audio appears silent")
            results.append({"persona": persona, "generation_seconds": round(time.monotonic() - started, 2),
                            "audio_seconds": round(duration, 2), "sample_rate": audio.getframerate(),
                            "bytes": output.stat().st_size, "peak": peak})
        print(json.dumps(results[-1]), flush=True)
    (args.output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
