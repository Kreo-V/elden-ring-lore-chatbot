"""Bound spoken previews and finish generated PCM audio with a gentle fade."""
import array
import re
import wave


def speech_preview(text: str, limit: int) -> tuple[str, bool]:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean, False
    first = re.split(r"(?<=[.!?])\s+", clean, maxsplit=1)[0]
    if len(first) <= limit:
        return first, True
    cut = first[:max(1, limit - 1)]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:–—-") + "…", True


def fade_out_wav(path, seconds=.18, max_seconds=None):
    with wave.open(str(path), "rb") as audio:
        params = audio.getparams()
        if params.sampwidth != 2:
            raise ValueError("Expected 16-bit PCM audio")
        samples = array.array("h", audio.readframes(params.nframes))
    if max_seconds is not None:
        frames = min(params.nframes, max(1, int(params.framerate * max_seconds)))
        samples = samples[:frames * params.nchannels]
        params = params._replace(nframes=frames)
    if params.nframes < 2:
        return
    count = min(params.nframes, max(2, int(params.framerate * seconds)))
    start = params.nframes - count
    for frame in range(count):
        gain = 1 - frame / (count - 1)
        for channel in range(params.nchannels):
            index = (start + frame) * params.nchannels + channel
            samples[index] = round(samples[index] * gain)
    with wave.open(str(path), "wb") as audio:
        audio.setparams(params)
        audio.writeframes(samples.tobytes())
