import json
from pathlib import Path
from unittest.mock import patch
import subprocess

import pytest
from voice.linux_speech import synthesize_linux
from voice.render_linux import audio_sections, enable_mapped_checkpoints


def test_long_audio_sections_preserve_all_samples_and_bound_size():
    import numpy as np
    rate = 22050
    audio = np.ones(int(rate * 10.1))
    for second in (1.5, 3, 4.5, 6, 7.5, 9):
        second = int(second * rate)
        audio[second:second + rate // 10] = 0
    sections = list(audio_sections(audio, rate))
    assert len(sections) >= 5
    assert all(0 < len(section) <= rate * 2 for section in sections)
    np.testing.assert_array_equal(np.concatenate(sections), audio)
    assert len(sections[0]) == int(1.5 * rate)


def test_checkpoint_mapping_preserves_loader_options_and_skips_streams(tmp_path):
    import io
    from types import SimpleNamespace
    import zipfile
    checkpoint = tmp_path / "model.pth"
    with zipfile.ZipFile(checkpoint, "w") as archive:
        archive.writestr("data", "weights")
    calls = []
    torch = SimpleNamespace(load=lambda *args, **kwargs: calls.append(kwargs))
    enable_mapped_checkpoints(torch)
    torch.load(checkpoint, weights_only=False, map_location="cpu")
    assert calls[-1] == {"mmap": True, "weights_only": False, "map_location": "cpu"}
    torch.load(io.BytesIO(b"stream"))
    assert "mmap" not in calls[-1]


def test_linux_speech_passes_text_as_file_and_runs_conversion_after_piper(tmp_path):
    calls = []
    def run(args, **kwargs):
        calls.append((args, kwargs))
        assert kwargs["check"] is True
        if len(calls) == 1:
            text = Path(args[args.index("--input-file") + 1]).read_text(encoding="utf-8")
            assert text == "Thou art welcome; $(do not execute)."
        else:
            job = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
            assert job["persona"] == "ranni"
            assert job["output"] == str(tmp_path / "out.wav")
    with patch("voice.linux_speech.subprocess.run", side_effect=run):
        synthesize_linux("Thou art welcome; $(do not execute).", "ranni", tmp_path / "out.wav")
    assert len(calls) == 2


def test_failed_base_speech_does_not_start_rvc(tmp_path):
    with patch("voice.linux_speech.subprocess.run", side_effect=subprocess.CalledProcessError(1, "piper")) as run:
        with pytest.raises(subprocess.CalledProcessError):
            synthesize_linux("Hello", "melina", tmp_path / "out.wav")
        assert run.call_count == 1
