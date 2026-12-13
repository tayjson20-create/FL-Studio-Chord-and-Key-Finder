"""Tests for diatonic chord picking from melody segments.

Hand-built notes + a known scale prove we choose chords that cover
melody tones (e.g. C–E–G under C major → C).
"""

from __future__ import annotations

from fl_chord_key.chords import generate_progression
from fl_chord_key.pitch import NoteEvent
from fl_chord_key.segment import MelodySegment


def _note(midi: int, start: float, end: float) -> NoteEvent:
    """Helper NoteEvent with full confidence."""
    return NoteEvent(midi=midi, start_s=start, end_s=end, confidence=1.0)


def _seg(index: int, start: float, end: float, midis: list[int]) -> MelodySegment:
    """One segment with equal-length notes inside the window."""
    notes = []
    if midis:
        slot = (end - start) / len(midis)
        for i, midi in enumerate(midis):
            notes.append(_note(midi, start + i * slot, start + (i + 1) * slot))
    return MelodySegment(index=index, start_s=start, end_s=end, notes=tuple(notes))


def test_c_major_triad_melody_picks_c_chord():
    """Melody C–E–G in C major should yield a C major triad label."""
    segments = [_seg(0, 0.0, 1.0, [60, 64, 67])]  # C4 E4 G4
    progression = generate_progression(segments, tonic="C", scale="major")

    assert len(progression) == 1
    assert progression[0].label == "C"
    assert set(progression[0].pitch_classes) == {0, 4, 7}


def test_d_f_a_in_c_major_picks_d_minor():
    """D–F–A under C major is the ii chord → Dm."""
    segments = [_seg(0, 0.0, 1.0, [62, 65, 69])]  # D4 F4 A4
    progression = generate_progression(segments, tonic="C", scale="major")

    assert len(progression) == 1
    assert progression[0].label == "Dm"


def test_empty_segment_skips_chord():
    """A window with no notes should not invent a chord."""
    segments = [_seg(0, 0.0, 1.0, [])]
    progression = generate_progression(segments, tonic="C", scale="major")
    assert progression == []


def test_two_segments_make_two_chords():
    """Two windows → two chord events in order."""
    segments = [
        _seg(0, 0.0, 1.0, [60, 64, 67]),  # C
        _seg(1, 1.0, 2.0, [67, 71, 74]),  # G B D → G
    ]
    progression = generate_progression(segments, tonic="C", scale="major")
    assert [c.label for c in progression] == ["C", "G"]


def test_pentatonic_chords_are_real_triads():
    """A lone A in A minor pentatonic must not become a stacked-4ths "A".

    Skipping every other note of a 5-note scale gives A–D–G, which is not
    a triad. Chords should come from the parent scale (A natural minor),
    so the label and the actual notes agree.
    """
    segments = [_seg(0, 0.0, 1.0, [69])]  # A4
    progression = generate_progression(
        segments, tonic="A", scale="minor_pentatonic"
    )

    assert progression[0].label == "Am"
    assert set(progression[0].pitch_classes) == {9, 0, 4}  # A C E
