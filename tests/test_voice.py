"""Tests for basic chord voice-leading.

We check that consecutive chords are voiced in a mid register and that
voices do not leap wildly when a nearby octave choice exists.
"""

from __future__ import annotations

from fl_chord_key.chords import ChordEvent, smooth_voice_leading


def _chord(label: str, pcs: tuple[int, ...], start: float, end: float, index: int) -> ChordEvent:
    """Build a ChordEvent without voicing yet."""
    return ChordEvent(
        label=label,
        pitch_classes=pcs,
        start_s=start,
        end_s=end,
        segment_index=index,
        voiced_midi=(),
    )


def test_first_chord_voiced_near_mid_register():
    """C major (0,4,7) should land as closed MIDI notes around C3–G3."""
    progression = [_chord("C", (0, 4, 7), 0.0, 1.0, 0)]
    voiced = smooth_voice_leading(progression)

    assert len(voiced) == 1
    assert voiced[0].voiced_midi == (48, 52, 55)  # C3 E3 G3


def test_consecutive_chords_prefer_small_motion():
    """C → Am should keep common tones and avoid huge leaps."""
    # C = 0,4,7 and Am = 9,0,4 share C and E.
    progression = [
        _chord("C", (0, 4, 7), 0.0, 1.0, 0),
        _chord("Am", (9, 0, 4), 1.0, 2.0, 1),
    ]
    voiced = smooth_voice_leading(progression)
    first = voiced[0].voiced_midi
    second = voiced[1].voiced_midi

    assert first == (48, 52, 55)
    # A reasonable close Am above/around that: A2=45, C3=48, E3=52
    # or C3=48, E3=52, A3=57 — either keeps small motion.
    assert second
    # Average absolute motion from sorted previous tones should be modest.
    motion = sum(abs(a - b) for a, b in zip(sorted(first), sorted(second), strict=False))
    # Pad if different lengths (7ths later); for triads lengths match.
    assert motion <= 12


def test_empty_progression_stays_empty():
    """No chords → no voicing work."""
    assert smooth_voice_leading([]) == []
