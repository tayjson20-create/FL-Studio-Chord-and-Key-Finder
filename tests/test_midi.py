"""Tests for chord progression MIDI export.

Writes a tiny .mid under pytest's tmp_path and checks note count / timing
with the mido library (same library the exporter uses).
"""

from __future__ import annotations

from pathlib import Path

import mido

from fl_chord_key.chords import ChordEvent
from fl_chord_key.midi_export import export_chords_midi


def _voiced(
    label: str,
    pcs: tuple[int, ...],
    midis: tuple[int, ...],
    start: float,
    end: float,
    index: int,
) -> ChordEvent:
    """ChordEvent that already has voice-leading MIDI numbers."""
    return ChordEvent(
        label=label,
        pitch_classes=pcs,
        start_s=start,
        end_s=end,
        segment_index=index,
        voiced_midi=midis,
    )


def test_export_writes_midi_with_chord_notes(tmp_path: Path):
    """One C major chord for 1 second should produce 3 note-on / note-off pairs."""
    progression = [_voiced("C", (0, 4, 7), (48, 52, 55), 0.0, 1.0, 0)]
    out = tmp_path / "chords.mid"

    path = export_chords_midi(progression, out, bpm=120)

    assert path == out
    assert out.is_file()
    mid = mido.MidiFile(str(out))
    note_ons = [m for t in mid.tracks for m in t if m.type == "note_on" and m.velocity > 0]
    note_offs = [
        m
        for t in mid.tracks
        for m in t
        if m.type == "note_off" or (m.type == "note_on" and m.velocity == 0)
    ]
    assert {m.note for m in note_ons} == {48, 52, 55}
    assert len(note_ons) == 3
    assert len(note_offs) == 3


def test_export_empty_progression_still_writes_file(tmp_path: Path):
    """Empty progression should create a valid (silent) MIDI file."""
    out = tmp_path / "empty.mid"
    export_chords_midi([], out, bpm=100)
    mid = mido.MidiFile(str(out))
    assert mid is not None


def test_export_rejects_chords_without_voicing(tmp_path: Path):
    """Chords missing voiced_midi should raise a clear error."""
    bare = ChordEvent(
        label="C",
        pitch_classes=(0, 4, 7),
        start_s=0.0,
        end_s=1.0,
        segment_index=0,
        voiced_midi=(),
    )
    try:
        export_chords_midi([bare], tmp_path / "bad.mid")
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "voiced" in str(exc).lower()
