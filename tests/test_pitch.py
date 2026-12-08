"""Tests for melody pitch extraction (pipeline stage 2).

Proves librosa pYIN + note segmentation on known tones:
the A4 sine fixture should become MIDI 69; silence should yield no notes.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from fl_chord_key.audio import AudioBuffer, load_audio
from fl_chord_key.pitch import extract_melody_notes


def test_sine_a4_extracts_midi_69(sine_a4_wav: Path):
    """A 440 Hz sine should produce one dominant note at MIDI 69 (A4)."""
    buffer = load_audio(sine_a4_wav)
    notes = extract_melody_notes(buffer)

    assert notes, "expected at least one note from the A4 sine"
    # Prefer the longest note if pYIN splits the tone into a few segments.
    best = max(notes, key=lambda n: n.end_s - n.start_s)
    assert best.midi == 69
    # Cover a meaningful chunk of the ~0.25 s clip (not just a blip).
    assert (best.end_s - best.start_s) >= 0.1
    assert 0.0 <= best.confidence <= 1.0


def test_silent_buffer_returns_no_notes():
    """Near-silent audio should return an empty list, not crash."""
    sample_rate = 22050
    samples = np.zeros(sample_rate // 4, dtype=np.float32)  # 0.25 s of silence
    buffer = AudioBuffer(
        samples=samples,
        sample_rate=sample_rate,
        path=Path("silent.wav"),
        source_channels=1,
    )
    notes = extract_melody_notes(buffer)
    assert notes == []
