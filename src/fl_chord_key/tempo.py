"""Tempo (BPM) detection — used when cutting a melody into bars.

Chord windows are sized from tempo (one bar or half-bar at that BPM).
If the user does not set a tempo, we estimate one from the audio with
librosa, then they can still override it in the window.
"""

from __future__ import annotations

import numpy as np

# Same range the UI steppers allow.
_MIN_BPM = 40
_MAX_BPM = 240
_DEFAULT_BPM = 120.0


def detect_bpm(
    samples: np.ndarray,
    sample_rate: int,
    *,
    fallback: float = _DEFAULT_BPM,
) -> float:
    """Guess a global tempo in beats-per-minute from mono audio.

    Uses librosa's beat tracker (onset strength → tempo). The result is
    rounded to a whole number and clamped to 40–240 so it always fits the
    UI. Sparse melodies without a clear pulse can be wrong — that is why
    the window still lets you edit BPM by hand.

    Args:
        samples: 1-D float mono waveform.
        sample_rate: Samples per second.
        fallback: Value used when estimation fails or returns 0.

    Returns:
        A whole-number BPM in ``[_MIN_BPM, _MAX_BPM]``.
    """
    if samples.size == 0 or sample_rate <= 0:
        return _clamp_bpm(fallback)

    import librosa

    try:
        # beat_track returns tempo as a 1-element array even for mono audio.
        tempo, _beats = librosa.beat.beat_track(
            y=np.asarray(samples, dtype=np.float32),
            sr=sample_rate,
            start_bpm=fallback,
        )
        bpm = float(np.atleast_1d(tempo)[0])
    except Exception:  # noqa: BLE001 — never crash analysis over a tempo miss
        return _clamp_bpm(fallback)

    if not np.isfinite(bpm) or bpm <= 0:
        return _clamp_bpm(fallback)

    # Melody-only loops often get half- or double-time guesses. Nudge toward
    # a typical production range without fighting a clear mid-tempo answer.
    bpm = _prefer_mid_tempo(bpm)
    return _clamp_bpm(round(bpm))


def _prefer_mid_tempo(bpm: float) -> float:
    """Fold very slow / very fast estimates into a more usable octave."""
    while bpm < 70 and bpm * 2 <= _MAX_BPM:
        bpm *= 2
    while bpm > 180 and bpm / 2 >= _MIN_BPM:
        bpm /= 2
    return bpm


def _clamp_bpm(bpm: float) -> float:
    """Keep BPM inside the UI's allowed range."""
    return float(min(_MAX_BPM, max(_MIN_BPM, bpm)))
