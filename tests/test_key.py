"""Tests for key detection (tonic + major/minor).

We feed hand-built NoteEvents (not audio) so the test proves the
music-theory scoring, not the pitch tracker. Durations weight the
pitch-class histogram — longer notes count more.
"""

from __future__ import annotations

from fl_chord_key.pitch import NoteEvent
from fl_chord_key.key import detect_key


def _note(midi: int, start: float, end: float) -> NoteEvent:
    """Helper: build a NoteEvent with a dummy confidence of 1.0."""
    return NoteEvent(midi=midi, start_s=start, end_s=end, confidence=1.0)


def test_c_major_scale_notes_detect_as_c_major():
    """A C-major scale run should pick tonic C and mode major."""
    # MIDI: C4=60, D4=62, E4=64, F4=65, G4=67, A4=69, B4=71, C5=72
    midis = [60, 62, 64, 65, 67, 69, 71, 72]
    notes = [_note(m, i * 0.2, (i + 1) * 0.2) for i, m in enumerate(midis)]

    result = detect_key(notes)

    assert result is not None
    assert result.tonic == "C"
    assert result.mode == "major"
    assert 0.0 < result.confidence <= 1.0


def test_a_natural_minor_notes_detect_as_a_minor():
    """A natural-minor (Aeolian) run should pick tonic A and mode minor."""
    # A3=57, B3=59, C4=60, D4=62, E4=64, F4=65, G4=67, A4=69
    midis = [57, 59, 60, 62, 64, 65, 67, 69]
    notes = [_note(m, i * 0.2, (i + 1) * 0.2) for i, m in enumerate(midis)]

    result = detect_key(notes)

    assert result is not None
    assert result.tonic == "A"
    assert result.mode == "minor"
    assert 0.0 < result.confidence <= 1.0


def test_empty_notes_returns_none():
    """No melody notes → no key guess (avoid fake certainty)."""
    assert detect_key([]) is None
