"""One RVC conversion per process. Input comes only from the private voice worker."""
import json
import os
from pathlib import Path
import sys
import zipfile


def enable_mapped_checkpoints(torch):
    """Map verified local ZIP checkpoints instead of duplicating their storage in RAM."""
    original = torch.load
    def load(path, *args, **kwargs):
        if isinstance(path, (str, Path)) and zipfile.is_zipfile(path):
            kwargs.setdefault("mmap", True)
        return original(path, *args, **kwargs)
    torch.load = load


def audio_sections(audio, rate):
    """Cover every source sample once, preferring quiet 1.5–2 second boundaries."""
    import numpy as np
    start = 0
    while start < len(audio):
        end = min(start + rate * 2, len(audio))
        if end < len(audio):
            width = max(1, rate // 100)
            candidates = range(start + rate * 3 // 2, end - width + 1, width)
            end = min(candidates, key=lambda pos: float(np.mean(audio[pos:pos + width] ** 2)))
        yield audio[start:end]
        start = end


def main():
    root = Path(__file__).resolve().parents[1]
    engine = root / ".voice-engine"
    sys.path.insert(0, str(engine))
    os.chdir(engine)
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if job["persona"] not in {"ranni", "melina"}:
        raise ValueError("Unknown character")
    import torch
    torch.set_num_threads(2)
    if os.environ.get("VOICE_MMAP") == "1":
        enable_mapped_checkpoints(torch)
    from rvc import Config, RVClass
    print("Loading RVC analysis models", flush=True)
    config = Config(cpu_mode=True, is_half=False, embedder_model="contentvec_base", f0_method="rmvpe", log_level="warning")
    if config.hubert_model is None or config.rmvpe_model is None:
        raise RuntimeError("RVC analysis models could not load")
    models = root / "data" / "voices" / job["persona"]
    print("Loading character model: " + job["persona"], flush=True)
    converter = RVClass(config=config, pth_path=str(models / "model.pth"))
    # Bound activation memory by converting short sections, including pitch extraction.
    # Prefer a low-energy cut near each boundary to reduce audible seams.
    import numpy as np
    import soundfile as sf
    import tempfile
    audio, rate = sf.read(job["source"])
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    max_seconds = max(.5, min(10., float(os.environ.get("VOICE_MAX_SECONDS", "4"))))
    if len(audio) > int(rate * max_seconds):
        width = max(1, rate // 100)
        end = int(rate * max_seconds)
        candidates = range(max(width, end - rate // 2), end - width + 1, width)
        end = min(candidates, key=lambda pos: float(np.mean(audio[pos:pos + width] ** 2)))
        audio = audio[:end]
    with tempfile.TemporaryDirectory(prefix="rvc-chunks-") as folder:
        source = Path(folder) / "source.wav"
        sf.write(source, audio, rate)
        converter.convert(input_path=str(source), output_path=job["output"],
                          index_path=str(models / "model.index"), pitch=0, index_rate=.65, protect=.33)


if __name__ == "__main__":
    main()
