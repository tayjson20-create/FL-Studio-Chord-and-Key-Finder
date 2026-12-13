"""Tests for bar / half-bar melody segmentation.

Uses hand-timed NoteEvents so we prove the grid math, not the pitch tracker.
Default feel: 4/4 at a given BPM (user-set later via CLI).
"""

from __future__ import annotations

from fl_chord_key.pitch import NoteEvent
from fl_chord_key.segment import segment_melody


def _note(midi: int, start: float, end: float) -> NoteEvent:
    """Helper NoteEvent with full confidence."""
    return NoteEvent(midi=midi, start_s=start, end_s=end, confidence=1.0)


def test_half_bar_segments_at_120_bpm():
    """At 120 BPM, a half-bar is 1.0 s — two notes in different halves split."""
    # 120 BPM, 4/4 → one beat = 0.5 s, half-bar = 1.0 s, bar = 2.0 s.
    notes = [
        _note(60, 0.0, 0.8),   # first half-bar [0, 1)
        _note(64, 1.1, 1.8),   # second half-bar [1, 2)
    ]
    segments = segment_melody(notes, bpm=120, grid="half_bar")

    assert len(segments) == 2
    assert segments[0].start_s == 0.0
    assert segments[0].end_s == 1.0
    assert [n.midi for n in segments[0].notes] == [60]
    assert segments[1].start_s == 1.0
    assert segments[1].end_s == 2.0
    assert [n.midi for n in segments[1].notes] == [64]


def test_bar_grid_keeps_both_notes_in_one_bar():
    """Same notes under a full-bar grid land in a single 2 s window at 120 BPM."""
    notes = [
        _note(60, 0.0, 0.8),
        _note(64, 1.1, 1.8),
    ]
    segments = segment_melody(notes, bpm=120, grid="bar")

    assert len(segments) == 1
    assert segments[0].start_s == 0.0
    assert segments[0].end_s == 2.0
    assert [n.midi for n in segments[0].notes] == [60, 64]


def test_empty_notes_returns_no_segments():
    """No melody → no segments."""
    assert segment_melody([], bpm=120) == []
