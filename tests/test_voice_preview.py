import array
import wave

from voice.preview import speech_preview, fade_out_wav


def test_two_sentences_and_long_sentence_preview():
    assert speech_preview("Welcome, Tarnished.", 160) == ("Welcome, Tarnished.", False)
    assert speech_preview("Welcome, Tarnished. " + "More lore. " * 30, 160) == ("Welcome, Tarnished. More lore.", True)
    assert speech_preview("One. Two. Three.", 160) == ("One. Two.", True)
    result, shortened = speech_preview("The archives contain many forgotten stories " * 10, 160)
    assert shortened and len(result) <= 160 and result.endswith("…")


def test_audio_is_duration_bounded_and_fades_to_silence_without_changing_start(tmp_path):
    target = tmp_path / "audio.wav"
    with wave.open(str(target), "wb") as audio:
        audio.setparams((1, 2, 1000, 1000, "NONE", "not compressed"))
        audio.writeframes(array.array("h", [1000] * 1000).tobytes())
    fade_out_wav(target, seconds=.2, max_seconds=.5)
    with wave.open(str(target)) as audio:
        assert audio.getframerate() == 1000
        assert audio.getnframes() == 500
        samples = array.array("h", audio.readframes(500))
    assert all(value == 1000 for value in samples[:300])
    assert samples[-1] == 0
    assert all(a >= b for a, b in zip(samples[300:], samples[301:]))
