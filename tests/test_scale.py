"""Tests for specific scale matching + close alternatives.

Hand-built NoteEvents exercise the scale templates (Dorian, major, …)
without needing audio files.
"""

from __future__ import annotations

from fl_chord_key.pitch import NoteEvent
from fl_chord_key.scale import match_scale


def _note(midi: int, start: float, end: float) -> NoteEvent:
    """Helper: build a NoteEvent with confidence 1.0."""
    return NoteEvent(midi=midi, start_s=start, end_s=end, confidence=1.0)


def _notes_from_midis(midis: list[int]) -> list[NoteEvent]:
    """One equal-length note per MIDI value, chained in time."""
    return [_note(m, i * 0.2, (i + 1) * 0.2) for i, m in enumerate(midis)]


def test_c_major_scale_matches_c_major():
    """Ionian / major template should win for a C major run."""
    # C D E F G A B C
    notes = _notes_from_midis([60, 62, 64, 65, 67, 69, 71, 72])
    result = match_scale(notes)

    assert result is not None
    assert result.tonic == "C"
    assert result.scale == "major"
    assert 0.0 < result.confidence <= 1.0
    # Clear full-scale run may have no "close" alternatives — that is fine.
    assert isinstance(result.alternatives, tuple)


def test_d_dorian_notes_match_d_dorian():
    """D E F G A B C should prefer D Dorian over plain D minor / C major."""
    # D4=62, E4=64, F4=65, G4=67, A4=69, B4=71, C5=72, D5=74
    notes = _notes_from_midis([62, 64, 65, 67, 69, 71, 72, 74])
    result = match_scale(notes)

    assert result is not None
    assert result.tonic == "D"
    assert result.scale == "dorian"


def test_sparse_major_triad_lists_close_alternatives():
    """C–E–G alone is ambiguous — expect nearby alternatives (e.g. pentatonic)."""
    # C4, E4, G4 with equal length — fits major and major pentatonic well.
    notes = _notes_from_midis([60, 64, 67])
    result = match_scale(notes)

    assert result is not None
    assert result.tonic == "C"
    assert result.scale in {"major", "major_pentatonic"}
    assert len(result.alternatives) >= 1


def test_empty_notes_returns_none():
    """No notes → no scale guess."""
    assert match_scale([]) is None
