"""Tests for BPM detection from audio.

A synthetic click track at a known tempo proves we read the pulse, not
just return the default 120.
"""

from __future__ import annotations

import numpy as np

from fl_chord_key.tempo import detect_bpm


def _click_track(*, bpm: float, bars: int = 4, sr: int = 22050) -> np.ndarray:
    """Short clicks on every beat — a clear pulse for the beat tracker."""
    seconds_per_beat = 60.0 / bpm
    duration_s = bars * 4 * seconds_per_beat
    n = int(duration_s * sr)
    y = np.zeros(n, dtype=np.float32)
    click_len = int(0.01 * sr)
    t = 0.0
    while t < duration_s:
        start = int(t * sr)
        end = min(n, start + click_len)
        # Decaying click so onsets are sharp.
        env = np.linspace(1.0, 0.0, end - start, dtype=np.float32)
        y[start:end] += env
        t += seconds_per_beat
    return y


def test_detect_bpm_finds_120_click_track() -> None:
    """A 120 BPM click track should land near 120 (not stuck on a fallback)."""
    y = _click_track(bpm=120.0)
    bpm = detect_bpm(y, 22050)
    assert abs(bpm - 120) <= 5


def test_detect_bpm_finds_90_click_track() -> None:
    """A slower pulse should not be reported as the default 120."""
    y = _click_track(bpm=90.0)
    bpm = detect_bpm(y, 22050)
    assert abs(bpm - 90) <= 5


def test_detect_bpm_empty_audio_uses_fallback() -> None:
    """Silence / empty input must still return a usable BPM."""
    assert detect_bpm(np.zeros(0, dtype=np.float32), 22050) == 120.0
