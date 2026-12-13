"""Chord generation — pipeline stage 4b (diatonic chords from melody).

For each melody segment, pick a diatonic triad (or simple 7th) from the
detected scale that best covers the melody pitch classes in that window.

“Diatonic” means: chord tones are built by stacking scale degrees
(root → skip one → skip one), not by grabbing random chromatic notes.
"""

from __future__ import annotations

from dataclasses import dataclass

from fl_chord_key.key import _PC_NAMES
from fl_chord_key.pitch import NoteEvent
from fl_chord_key.scale import _SCALE_INTERVALS
from fl_chord_key.segment import MelodySegment

# Map pitch-class name → 0..11 for tonic lookup.
_PC_INDEX = {name: i for i, name in enumerate(_PC_NAMES)}

# Stacking thirds only works on 7-note scales. In a 5-note pentatonic,
# "skip one" jumps a 4th (A–D–G), which is not a triad. So pentatonics
# borrow chords from the 7-note scale they sit inside: every pentatonic
# note is in that parent, so the chords still fit the melody.
_CHORD_SOURCE_SCALE = {
    "major_pentatonic": "major",
    "minor_pentatonic": "natural_minor",
}


@dataclass(frozen=True)
class ChordEvent:
    """One chord placed on a melody segment.

    Attributes:
        label: Readable symbol, e.g. ``C``, ``Dm``, ``G7``.
        pitch_classes: Chord tones as pitch classes 0–11.
        start_s: Window start (from the segment).
        end_s: Window end.
        segment_index: Which segment this chord belongs to.
        voiced_midi: Concrete MIDI note numbers after voice-leading
            (empty until ``smooth_voice_leading`` runs).
    """

    label: str
    pitch_classes: tuple[int, ...]
    start_s: float
    end_s: float
    segment_index: int
    voiced_midi: tuple[int, ...] = ()


@dataclass(frozen=True)
class _ChordCandidate:
    """Internal diatonic chord option before scoring against a melody."""

    label: str
    pitch_classes: frozenset[int]


def generate_progression(
    segments: list[MelodySegment],
    *,
    tonic: str,
    scale: str,
) -> list[ChordEvent]:
    """Choose one diatonic chord per non-empty segment.

    Args:
        segments: Bar / half-bar windows from ``segment_melody``.
        tonic: Scale tonic name, e.g. ``\"C\"``.
        scale: Scale id from ``match_scale``, e.g. ``\"major\"``.

    Returns:
        Chord events in time order (empty segments omitted).
    """
    candidates = _diatonic_candidates(tonic=tonic, scale=scale)
    progression: list[ChordEvent] = []
    for seg in segments:
        if not seg.notes:
            continue
        best = _best_chord_for_notes(seg.notes, candidates)
        if best is None:
            continue
        progression.append(
            ChordEvent(
                label=best.label,
                pitch_classes=tuple(sorted(best.pitch_classes)),
                start_s=seg.start_s,
                end_s=seg.end_s,
                segment_index=seg.index,
            )
        )
    return progression


def _diatonic_candidates(*, tonic: str, scale: str) -> list[_ChordCandidate]:
    """Build triads and simple 7ths by stacking thirds along the scale."""
    if tonic not in _PC_INDEX:
        raise ValueError(f"Unknown tonic: {tonic}")
    if scale not in _SCALE_INTERVALS:
        raise ValueError(f"Unknown scale: {scale}")
    scale = _CHORD_SOURCE_SCALE.get(scale, scale)

    tonic_pc = _PC_INDEX[tonic]
    # Absolute pitch classes of the scale, in ascending degree order.
    degrees = [(tonic_pc + step) % 12 for step in _SCALE_INTERVALS[scale]]
    n = len(degrees)
    if n < 3:
        return []

    candidates: list[_ChordCandidate] = []
    for i in range(n):
        root = degrees[i]
        third = degrees[(i + 2) % n]
        fifth = degrees[(i + 4) % n]
        seventh = degrees[(i + 6) % n]

        triad_pcs = frozenset({root, third, fifth})
        triad_label = _chord_label(root, third, fifth, seventh=None)
        candidates.append(_ChordCandidate(label=triad_label, pitch_classes=triad_pcs))

        # Simple 7th: same triad plus the next stacked third.
        seventh_pcs = frozenset({root, third, fifth, seventh})
        seventh_label = _chord_label(root, third, fifth, seventh=seventh)
        candidates.append(
            _ChordCandidate(label=seventh_label, pitch_classes=seventh_pcs)
        )

    return candidates


def _chord_label(
    root: int, third: int, fifth: int, seventh: int | None
) -> str:
    """Name a chord from interval shapes (C, Dm, Bdim, G7, Fmaj7, …)."""
    root_name = _PC_NAMES[root]
    third_iv = (third - root) % 12
    fifth_iv = (fifth - root) % 12

    # Triad quality from 3rd + 5th size in semitones.
    if third_iv == 4 and fifth_iv == 7:
        quality = "maj"
    elif third_iv == 3 and fifth_iv == 7:
        quality = "min"
    elif third_iv == 3 and fifth_iv == 6:
        quality = "dim"
    elif third_iv == 4 and fifth_iv == 8:
        quality = "aug"
    else:
        quality = "maj"  # fallback for odd scale stacks

    if seventh is None:
        if quality == "maj":
            return root_name  # plain major triad: "C"
        if quality == "min":
            return f"{root_name}m"
        if quality == "dim":
            return f"{root_name}dim"
        return f"{root_name}aug"

    seventh_iv = (seventh - root) % 12
    # maj7 = major triad + major 7; 7 = dominant/minor + minor 7; m7b5 etc. simplified.
    if quality == "maj" and seventh_iv == 11:
        return f"{root_name}maj7"
    if quality == "maj" and seventh_iv == 10:
        return f"{root_name}7"
    if quality == "min" and seventh_iv == 10:
        return f"{root_name}m7"
    if quality == "dim" and seventh_iv == 10:
        return f"{root_name}m7b5"
    if quality == "dim" and seventh_iv == 9:
        return f"{root_name}dim7"
    return f"{root_name}7"


def _best_chord_for_notes(
    notes: list[NoteEvent] | tuple[NoteEvent, ...],
    candidates: list[_ChordCandidate],
) -> _ChordCandidate | None:
    """Pick the candidate whose chord tones best cover the melody.

    Score = duration of melody notes that land on chord tones, minus a
    small penalty for melody notes outside the chord. Prefer fewer chord
    tones on a tie so a triad wins over a 7th when the 7th is unused.
    """
    if not notes or not candidates:
        return None

    best: _ChordCandidate | None = None
    best_score = float("-inf")

    for cand in candidates:
        covered = 0.0
        outside = 0.0
        for note in notes:
            pc = int(note.midi) % 12
            dur = max(note.duration_s, 0.0)
            if pc in cand.pitch_classes:
                covered += dur
            else:
                outside += dur
        score = covered - 0.35 * outside
        # Tie-break: smaller chords first (triad over 7th if scores equal).
        tie = -0.01 * len(cand.pitch_classes)
        total = score + tie
        if total > best_score:
            best_score = total
            best = cand

    # If nothing was covered at all, still return the least-bad candidate.
    return best


def smooth_voice_leading(
    progression: list[ChordEvent],
    *,
    center_midi: int = 48,
) -> list[ChordEvent]:
    """Place each chord in MIDI space with small motion between chords.

    First chord: closed position with the root near ``center_midi`` (default C3).
    Later chords: pick an octave for each pitch class that stays close to the
    previous chord's notes (common tones can stay put).

    This is intentionally simple — not Drop-2 or jazz voicing packs.
    """
    if not progression:
        return []

    voiced: list[ChordEvent] = []
    previous: tuple[int, ...] | None = None

    for chord in progression:
        if previous is None:
            midis = _voice_closed(chord.pitch_classes, center_midi=center_midi)
        else:
            midis = _voice_near_previous(chord.pitch_classes, previous)
        previous = midis
        voiced.append(
            ChordEvent(
                label=chord.label,
                pitch_classes=chord.pitch_classes,
                start_s=chord.start_s,
                end_s=chord.end_s,
                segment_index=chord.segment_index,
                voiced_midi=midis,
            )
        )
    return voiced


def _voice_closed(pitch_classes: tuple[int, ...], *, center_midi: int) -> tuple[int, ...]:
    """Build a closed-position chord near ``center_midi``.

    Sort pitch classes upward from the root-ish lowest tone placed near center.
    """
    if not pitch_classes:
        return ()
    pcs = sorted(pitch_classes)
    # Put the first PC in the octave nearest center, then stack the rest above.
    root_pc = pcs[0]
    root_midi = _nearest_midi(root_pc, target=center_midi)
    midis = [root_midi]
    for pc in pcs[1:]:
        # Keep going up from the previous tone (closed voicing).
        candidate = _nearest_midi(pc, target=midis[-1])
        if candidate < midis[-1]:
            candidate += 12
        midis.append(candidate)
    return tuple(midis)


def _voice_near_previous(
    pitch_classes: tuple[int, ...], previous: tuple[int, ...]
) -> tuple[int, ...]:
    """Voice a chord so each tone sits near the previous chord's register."""
    if not pitch_classes:
        return ()
    # Anchor around the average of the previous voicing.
    anchor = int(round(sum(previous) / len(previous)))
    midis: list[int] = []
    for pc in sorted(pitch_classes):
        # Prefer sticking on a common tone that already appears in previous.
        common = [m for m in previous if m % 12 == pc]
        if common:
            midis.append(min(common, key=lambda m: abs(m - anchor)))
        else:
            midis.append(_nearest_midi(pc, target=anchor))
    return tuple(sorted(midis))


def _nearest_midi(pitch_class: int, *, target: int) -> int:
    """MIDI note with this pitch class closest to ``target``."""
    # Try a few octaves around the target and pick the nearest.
    base = target - (target % 12) + (pitch_class % 12)
    choices = (base - 12, base, base + 12)
    return min(choices, key=lambda m: (abs(m - target), m))

