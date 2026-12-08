"""Tests for the audio loader (pipeline stage 1).

Checks that we can read a small WAV, get mono float samples, and
peak-normalize them. No real song file required — we use fixtures/sine_a4.wav.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from fl_chord_key.audio import AudioLoadError, load_audio


def test_load_sine_wav_returns_mono_normalized_buffer(sine_a4_wav: Path):
    """Loading the fixture should give a short mono buffer around 440 Hz length."""
    buffer = load_audio(sine_a4_wav)

    assert buffer.sample_rate == 22050
    assert buffer.source_channels == 1
    assert buffer.num_samples > 0
    assert buffer.samples.dtype == np.float32
    assert buffer.samples.ndim == 1
    # Peak normalize → loudest absolute sample should be ~1.
    assert pytest.approx(1.0, abs=1e-3) == float(np.max(np.abs(buffer.samples)))
    assert 0.2 <= buffer.duration_seconds <= 0.3


def test_load_missing_file_raises():
    """A bad path should raise our clear AudioLoadError, not a random traceback."""
    with pytest.raises(AudioLoadError, match="File not found"):
        load_audio("definitely_missing_loop_12345.wav")


def test_load_unsupported_extension_raises(tmp_path: Path):
    """Reject formats we do not handle yet."""
    fake = tmp_path / "notes.txt"
    fake.write_text("not audio", encoding="utf-8")
    with pytest.raises(AudioLoadError, match="Unsupported"):
        load_audio(fake)
