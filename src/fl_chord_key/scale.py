"""Scale matching — pipeline stage 3b (specific scale + alternatives).

After (or alongside) major/minor key detection, score the melody against
a small list of named scales (major, Dorian, pentatonics, …).

Each candidate is a tonic + scale template. We build a weighted template
(tonic emphasized, then fifth, then other scale tones) and correlate it
with the duration-weighted pitch-class histogram from the notes.

When scores are close, we surface alternatives so we do not fake certainty.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from fl_chord_key.key import _PC_NAMES, _pearson_corr, _pitch_class_histogram
from fl_chord_key.pitch import NoteEvent

# Scale templates as semitone steps from the tonic (0 = tonic).
# These are the “shapes” we try to match against the melody.
_SCALE_INTERVALS: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "natural_minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "minor_pentatonic": (0, 3, 5, 7, 10),
}

# How strongly each degree is weighted inside a scale template.
_WEIGHT_TONIC = 1.0
_WEIGHT_FIFTH = 0.85  # perfect fifth above tonic, if the scale includes it
_WEIGHT_OTHER = 0.55

# Alternatives within this correlation gap of the winner are “close”.
# Melodies are often mode-ambiguous, so we keep this fairly generous.
_ALT_SCORE_GAP = 0.20
_MAX_ALTERNATIVES = 3


@dataclass(frozen=True)
class ScaleGuess:
    """One tonic + scale candidate with a correlation score."""

    tonic: str
    scale: str
    score: float

    @property
    def label(self) -> str:
        """Readable label like ``D dorian`` or ``C major``."""
        return f"{self.tonic} {self.scale.replace('_', ' ')}"


@dataclass(frozen=True)
class ScaleResult:
    """Best scale match plus nearby alternatives.

    Attributes:
        tonic: Best-matching tonic name.
        scale: Scale id key, e.g. ``\"dorian\"`` or ``\"major\"``.
        confidence: 0–1 clarity vs the runner-up.
        score: Raw correlation of the best match.
        alternatives: Other close guesses (may be empty).
    """

    tonic: str
    scale: str
    confidence: float
    score: float
    alternatives: tuple[ScaleGuess, ...]

    @property
    def label(self) -> str:
        """Readable label like ``D dorian``."""
        return f"{self.tonic} {self.scale.replace('_', ' ')}"


def match_scale(notes: list[NoteEvent]) -> ScaleResult | None:
    """Pick the best tonic + scale for the melody notes.

    Returns ``None`` when there are no notes. Otherwise returns the top
    match and up to a few alternatives whose scores are close to the best.
    """
    if not notes:
        return None

    histogram = _pitch_class_histogram(notes)
    if float(np.sum(histogram)) <= 0.0:
        return None

    ranked = _rank_scales(histogram)
    best = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    confidence = _confidence(best.score, second.score if second else None)

    # Alternatives: other high-scoring guesses near the winner.
    alts: list[ScaleGuess] = []
    for guess in ranked[1:]:
        if best.score - guess.score > _ALT_SCORE_GAP:
            break
        alts.append(guess)
        if len(alts) >= _MAX_ALTERNATIVES:
            break

    return ScaleResult(
        tonic=best.tonic,
        scale=best.scale,
        confidence=confidence,
        score=best.score,
        alternatives=tuple(alts),
    )


def is_known_scale(tonic: str, scale: str) -> bool:
    """True if ``tonic`` (e.g. ``"F#"``) and ``scale`` (e.g. ``"dorian"``) are ones we support.

    Used to validate a scale the producer picks by hand before building chords.
    """
    return tonic in _PC_NAMES and scale in _SCALE_INTERVALS


def _rank_scales(histogram: np.ndarray) -> list[ScaleGuess]:
    """Score every tonic × scale pair; return best-first."""
    guesses: list[ScaleGuess] = []
    for tonic_pc in range(12):
        for scale_name, intervals in _SCALE_INTERVALS.items():
            template = _scale_template(tonic_pc, intervals)
            score = _pearson_corr(histogram, template)
            guesses.append(
                ScaleGuess(
                    tonic=_PC_NAMES[tonic_pc],
                    scale=scale_name,
                    score=score,
                )
            )
    guesses.sort(key=lambda g: g.score, reverse=True)
    return guesses


def _scale_template(tonic_pc: int, intervals: tuple[int, ...]) -> np.ndarray:
    """Build a 12-bin weight vector for one tonic + scale shape.

    Tonic gets the highest weight, the fifth (if present) next, other
    scale degrees a medium weight, and chromatic outsiders stay 0.
    """
    weights = np.zeros(12, dtype=np.float64)
    interval_set = set(intervals)
    for step in intervals:
        pc = (tonic_pc + step) % 12
        if step == 0:
            weights[pc] = _WEIGHT_TONIC
        elif step == 7 and 7 in interval_set:
            weights[pc] = _WEIGHT_FIFTH
        else:
            weights[pc] = _WEIGHT_OTHER
    return weights


def _confidence(best: float, second: float | None) -> float:
    """Combine absolute score strength with margin over the runner-up."""
    strength = max(0.0, min(1.0, (best + 1.0) / 2.0))
    if second is None:
        return strength
    margin = max(0.0, best - second)
    margin_term = max(0.0, min(1.0, margin * 5.0))
    return float(max(0.0, min(1.0, 0.5 * strength + 0.5 * margin_term)))
