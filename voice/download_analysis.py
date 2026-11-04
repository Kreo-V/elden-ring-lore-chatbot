"""Download and verify the analysis weights used by the pinned RVC engine."""
import hashlib
from pathlib import Path
from urllib.request import urlretrieve

directory = Path("/app/.voice-engine/assets/models")
directory.mkdir(parents=True, exist_ok=True)
models = [
    ("contentvec_base.pt", "hubert_base.pt", "f54b40fd2802423a5643779c4861af1e9ee9c1564dc9d32f54f20b5ffba7db96"),
    ("rmvpe.pt", "rmvpe.pt", "6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193"),
]
for name, remote, expected in models:
    target = directory / name
    urlretrieve("https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/main/" + remote, target)
    if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
        raise RuntimeError("Analysis weight checksum mismatch: " + name)
