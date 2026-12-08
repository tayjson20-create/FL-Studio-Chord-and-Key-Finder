"""Tests for the audio loader (pipeline stage 1).

Covers WAV + MP3 happy paths, stereo→mono mixdown, peak normalize,
and clear errors for bad paths/formats. Fixtures are generated locally —
no real song file required.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from fl_chord_key.audio import AudioLoadError, _peak_normalize, _to_mono, load_audio


def test_load_sine_wav_returns_mono_normalized_buffer(sine_a4_wav: Path):
    """Loading the WAV fixture should give a short mono buffer."""
    buffer = load_audio(sine_a4_wav)

    assert buffer.sample_rate == 22050
    assert buffer.source_channels == 1
    assert buffer.num_samples > 0
    assert buffer.samples.dtype == np.float32
    assert buffer.samples.ndim == 1
    assert pytest.approx(1.0, abs=1e-3) == float(np.max(np.abs(buffer.samples)))
    assert 0.2 <= buffer.duration_seconds <= 0.3
    assert buffer.path == sine_a4_wav.resolve()


def test_load_sine_mp3_returns_usable_mono_buffer(sine_a4_mp3: Path):
    """MP3 should load through bundled ffmpeg and look like the WAV case."""
    buffer = load_audio(sine_a4_mp3)

    assert buffer.source_channels >= 1
    assert buffer.samples.ndim == 1
    assert buffer.samples.dtype == np.float32
    assert buffer.num_samples > 0
    # MP3 is lossy — duration stays near 0.25s, peak still ~1 after normalize.
    assert 0.15 <= buffer.duration_seconds <= 0.4
    assert pytest.approx(1.0, abs=1e-2) == float(np.max(np.abs(buffer.samples)))


def test_wav_and_mp3_fixtures_have_similar_duration(
    sine_a4_wav: Path, sine_a4_mp3: Path
):
    """Same source tone in two formats should land at similar lengths."""
    wav_buf = load_audio(sine_a4_wav)
    mp3_buf = load_audio(sine_a4_mp3)
    assert abs(wav_buf.duration_seconds - mp3_buf.duration_seconds) < 0.1


def test_stereo_wav_is_mixed_down_to_mono(stereo_sine_wav: Path):
    """Stereo input should report 2 source channels but return a 1-D mono array."""
    buffer = load_audio(stereo_sine_wav)
    assert buffer.source_channels == 2
    assert buffer.samples.ndim == 1
    assert pytest.approx(1.0, abs=1e-3) == float(np.max(np.abs(buffer.samples)))


def test_quiet_wav_is_peak_normalized_to_one(quiet_sine_wav: Path):
    """A soft file should still end up with peak ≈ 1 after normalization."""
    buffer = load_audio(quiet_sine_wav)
    assert pytest.approx(1.0, abs=1e-3) == float(np.max(np.abs(buffer.samples)))


def test_to_mono_averages_channels():
    """Unit check: left=1, right=0 → mono average 0.5."""
    stereo = np.array([[1.0, 0.0], [1.0, 0.0]], dtype=np.float32)
    mono = _to_mono(stereo)
    assert mono.shape == (2,)
    assert np.allclose(mono, [0.5, 0.5])


def test_peak_normalize_silence_stays_zero():
    """All-zero input must not divide-by-zero; stays silent."""
    silent = np.zeros(8, dtype=np.float32)
    out = _peak_normalize(silent)
    assert np.allclose(out, 0.0)


def test_peak_normalize_scales_peak_to_one():
    """Any non-silent buffer should scale so max |sample| == 1."""
    samples = np.array([0.0, 0.25, -0.5], dtype=np.float32)
    out = _peak_normalize(samples)
    assert pytest.approx(1.0) == float(np.max(np.abs(out)))
    assert pytest.approx(0.5) == float(out[1])


def test_load_missing_file_raises():
    """A bad path should raise our clear AudioLoadError."""
    with pytest.raises(AudioLoadError, match="File not found"):
        load_audio("definitely_missing_loop_12345.wav")


def test_load_unsupported_extension_raises(tmp_path: Path):
    """Reject formats we do not handle yet."""
    fake = tmp_path / "notes.txt"
    fake.write_text("not audio", encoding="utf-8")
    with pytest.raises(AudioLoadError, match="Unsupported"):
        load_audio(fake)


def test_load_corrupt_wav_raises(tmp_path: Path):
    """A .wav named file that is not valid audio should fail clearly."""
    corrupt = tmp_path / "corrupt.wav"
    corrupt.write_bytes(b"this is not a wav file")
    with pytest.raises(AudioLoadError, match="Could not read"):
        load_audio(corrupt)
