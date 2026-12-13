"""Melody segmentation — pipeline stage 4a (bar / half-bar windows).

Splits timed NoteEvents onto a simple 4/4 grid so later chord picking
can choose one chord per window. Tempo is user-set or a default BPM
(tempo comes from the user or from ``detect_bpm`` in ``tempo.py``).

Example at 120 BPM:
  - 1 beat  = 0.5 s
  - half-bar (2 beats) = 1.0 s
  - bar (4 beats) = 2.0 s
"""

from __future__ import annotations

from dataclasses import dataclass

from fl_chord_key.pitch import NoteEvent

# Assumed meter for v1 windows — most FL loops we care about are 4/4.
_BEATS_PER_BAR = 4.0
_DEFAULT_BPM = 120.0


@dataclass(frozen=True)
class MelodySegment:
    """One time window of the melody plus the notes that fall in it.

    Attributes:
        index: 0-based window number along the timeline.
        start_s: Window start in seconds.
        end_s: Window end in seconds (exclusive for assignment).
        notes: Melody notes whose midpoint lands inside this window.
    """

    index: int
    start_s: float
    end_s: float
    notes: tuple[NoteEvent, ...]

    @property
    def duration_s(self) -> float:
        """Length of the window in seconds."""
        return self.end_s - self.start_s


def segment_melody(
    notes: list[NoteEvent],
    *,
    bpm: float = _DEFAULT_BPM,
    grid: str = "half_bar",
) -> list[MelodySegment]:
    """Chop melody notes into bar or half-bar windows.

    Args:
        notes: Timed melody events (can be empty).
        bpm: Tempo in beats per minute (must be > 0).
        grid: ``\"half_bar\"`` (2 beats) or ``\"bar\"`` (4 beats).

    Returns:
        Contiguous windows from time 0 through the end of the last note.
        Empty input → empty list. Windows with no notes are kept so the
        chord stage can still place a rest or a holding chord later.
    """
    if not notes:
        return []
    if bpm <= 0:
        raise ValueError(f"bpm must be positive, got {bpm}")

    window_s = _window_seconds(bpm=bpm, grid=grid)
    # Cover from 0 to the latest note release so leading silence is included.
    end_time = max(n.end_s for n in notes)
    if end_time <= 0:
        return []

    num_windows = int(end_time / window_s)
    if end_time > num_windows * window_s:
        num_windows += 1

    # Bucket notes by the window that contains each note's midpoint.
    buckets: list[list[NoteEvent]] = [[] for _ in range(num_windows)]
    for note in notes:
        mid = (note.start_s + note.end_s) / 2.0
        idx = int(mid / window_s)
        # Clamp floating-point edge cases to the last window.
        if idx < 0:
            idx = 0
        elif idx >= num_windows:
            idx = num_windows - 1
        buckets[idx].append(note)

    segments: list[MelodySegment] = []
    for i, bucket in enumerate(buckets):
        start = i * window_s
        segments.append(
            MelodySegment(
                index=i,
                start_s=start,
                end_s=start + window_s,
                notes=tuple(bucket),
            )
        )
    return segments


def _window_seconds(*, bpm: float, grid: str) -> float:
    """Convert BPM + grid name into a window length in seconds."""
    seconds_per_beat = 60.0 / bpm
    if grid == "half_bar":
        beats = _BEATS_PER_BAR / 2.0
    elif grid == "bar":
        beats = _BEATS_PER_BAR
    else:
        raise ValueError(f"grid must be 'half_bar' or 'bar', got {grid!r}")
    return beats * seconds_per_beat
