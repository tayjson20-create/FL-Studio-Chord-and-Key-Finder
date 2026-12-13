"""Key detection — pipeline stage 3 (tonic + major/minor).

Takes melody NoteEvents and guesses the most likely key by comparing
a duration-weighted pitch-class histogram against classic major/minor
key profiles (Krumhansl–Kessler style).

Pitch class = note name ignoring octave (C, C#, … B) → integers 0–11.
Later we will score richer scales (Dorian, Mixolydian, …) on top of this.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from fl_chord_key.pitch import NoteEvent

# Names for pitch classes 0..11 (C through B). We use sharps for black keys.
_PC_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# Krumhansl–Kessler key profiles: how "stable / expected" each scale degree
# feels in major vs minor (tonic is index 0 in these arrays).
# Higher weight = that degree is more characteristic of the mode.
_MAJOR_PROFILE = np.array(
    [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
    dtype=np.float64,
)
_MINOR_PROFILE = np.array(
    [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    dtype=np.float64,
)


@dataclass(frozen=True)
class KeyGuess:
    """One candidate key (tonic + major/minor) with a score.

    Attributes:
        tonic: Pitch-class name, e.g. ``\"C\"`` or ``\"F#\"``.
        mode: ``\"major\"`` or ``\"minor\"``.
        score: Correlation with the key profile (−1 … 1); higher is better.
    """

    tonic: str
    mode: str
    score: float

    @property
    def label(self) -> str:
        """Readable label like ``C major`` or ``A minor``."""
        return f"{self.tonic} {self.mode}"


@dataclass(frozen=True)
class KeyResult:
    """Best key guess plus a simple confidence value.

    Attributes:
        tonic: Best-matching tonic name.
        mode: ``\"major\"`` or ``\"minor\"``.
        confidence: 0–1 estimate of how clearly the best beat the runner-up.
        score: Raw correlation of the best match.
    """

    tonic: str
    mode: str
    confidence: float
    score: float

    @property
    def label(self) -> str:
        """Readable label like ``C major``."""
        return f"{self.tonic} {self.mode}"


def detect_key(notes: list[NoteEvent]) -> KeyResult | None:
    """Guess tonic + major/minor from melody notes.

    Builds a 12-bin pitch-class histogram weighted by note duration, then
    correlates it with rotated major and minor profiles for every tonic.
    Returns ``None`` when there are no notes to score.
    """
    if not notes:
        return None

    histogram = _pitch_class_histogram(notes)
    # All silence / zero duration → nothing to correlate.
    if float(np.sum(histogram)) <= 0.0:
        return None

    ranked = _rank_keys(histogram)
    best = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None

    # Confidence: how far the winner is ahead of #2, scaled into 0–1.
    confidence = _confidence_from_margin(best.score, second.score if second else None)

    return KeyResult(
        tonic=best.tonic,
        mode=best.mode,
        confidence=confidence,
        score=best.score,
    )


def _pitch_class_histogram(notes: list[NoteEvent]) -> np.ndarray:
    """Sum note durations into 12 pitch-class bins (C=0 … B=11)."""
    counts = np.zeros(12, dtype=np.float64)
    for note in notes:
        pc = int(note.midi) % 12
        # Longer notes count more — a held tonic matters more than a grace note.
        duration = max(note.duration_s, 0.0)
        counts[pc] += duration
    return counts


def _rank_keys(histogram: np.ndarray) -> list[KeyGuess]:
    """Score all 24 keys (12 tonics × major/minor) and sort best-first."""
    guesses: list[KeyGuess] = []
    for tonic_pc in range(12):
        for mode, profile in (("major", _MAJOR_PROFILE), ("minor", _MINOR_PROFILE)):
            # Rotate the profile so index 0 lines up with this tonic.
            rotated = np.roll(profile, tonic_pc)
            score = _pearson_corr(histogram, rotated)
            guesses.append(
                KeyGuess(tonic=_PC_NAMES[tonic_pc], mode=mode, score=score)
            )
    guesses.sort(key=lambda g: g.score, reverse=True)
    return guesses


def _pearson_corr(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson correlation between two vectors (−1 … 1).

    1.0 means the shapes match perfectly; ~0 means unrelated.
    """
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    a_dev = a - np.mean(a)
    b_dev = b - np.mean(b)
    denom = float(np.linalg.norm(a_dev) * np.linalg.norm(b_dev))
    if denom <= 1e-12:
        return 0.0
    return float(np.dot(a_dev, b_dev) / denom)


def _confidence_from_margin(best: float, second: float | None) -> float:
    """Turn the score gap vs runner-up into a 0–1 confidence.

    A big gap → high confidence; a photo finish → lower confidence.
    Also floors by the absolute strength of the best score.
    """
    # Map correlation (~0..1 typical for real melodies) into [0, 1].
    strength = max(0.0, min(1.0, (best + 1.0) / 2.0))
    if second is None:
        return strength
    margin = max(0.0, best - second)
    # Margins are often small (0.01–0.2); stretch them gently.
    margin_term = max(0.0, min(1.0, margin * 5.0))
    return float(max(0.0, min(1.0, 0.5 * strength + 0.5 * margin_term)))
