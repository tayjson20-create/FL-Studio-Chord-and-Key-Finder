"""Melody pitch extraction — pipeline stage 2.

Takes a normalized mono AudioBuffer and returns timed note events
(MIDI number + start/end times). Uses librosa's pYIN algorithm to
estimate fundamental frequency (f0) frame-by-frame, then merges
consecutive frames that share the same pitch into discrete notes.

Downstream stages (key/scale, chords) will consume these NoteEvents.
"""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np

from fl_chord_key.audio import AudioBuffer

# Melody-ish pitch range: C2 (~65 Hz) through C7 (~2093 Hz).
_FMIN_HZ = librosa.note_to_hz("C2")
_FMAX_HZ = librosa.note_to_hz("C7")

# Drop tiny blips — shorter than this is usually noise / onset jitter.
_MIN_NOTE_DURATION_S = 0.045


@dataclass(frozen=True)
class NoteEvent:
    """One melody note with timing.

    Attributes:
        midi: Nearest MIDI note number (A4 = 69 = 440 Hz).
        start_s: Note onset in seconds from the start of the buffer.
        end_s: Note offset in seconds.
        confidence: Mean voiced probability over the note's frames (0–1).
    """

    midi: int
    start_s: float
    end_s: float
    confidence: float

    @property
    def duration_s(self) -> float:
        """How long the note lasts in seconds."""
        return self.end_s - self.start_s

    @property
    def name(self) -> str:
        """Human-readable pitch name, e.g. ``A4``."""
        return librosa.midi_to_note(self.midi)


def extract_melody_notes(buffer: AudioBuffer) -> list[NoteEvent]:
    """Estimate melody notes from a mono audio buffer via pYIN.

    Steps:
      1. Run probabilistic YIN (pYIN) → f0 Hz + voiced probability per frame.
      2. Map voiced frames to nearest MIDI pitch.
      3. Merge runs of the same MIDI into NoteEvents; drop short blips.

    Returns an empty list for silence or buffers with no voiced frames.
    """
    if buffer.num_samples == 0:
        return []

    # Peak of near-silence stays ~0 after normalize; skip expensive pyin.
    if float(np.max(np.abs(buffer.samples))) < 1e-6:
        return []

    # f0: Hz or NaN when unvoiced. voiced_flag: bool. voiced_probs: 0–1.
    f0, voiced_flag, voiced_probs = librosa.pyin(
        buffer.samples.astype(np.float64, copy=False),
        fmin=_FMIN_HZ,
        fmax=_FMAX_HZ,
        sr=buffer.sample_rate,
    )

    # Time stamp for each analysis frame (center of the hop window).
    times = librosa.times_like(f0, sr=buffer.sample_rate)
    hop_s = float(times[1] - times[0]) if len(times) > 1 else 0.0

    return _frames_to_notes(f0, voiced_flag, voiced_probs, times, hop_s)


def _frames_to_notes(
    f0: np.ndarray,
    voiced_flag: np.ndarray,
    voiced_probs: np.ndarray,
    times: np.ndarray,
    hop_s: float,
) -> list[NoteEvent]:
    """Turn per-frame f0 into merged NoteEvent segments."""
    notes: list[NoteEvent] = []

    current_midi: int | None = None
    run_start_s = 0.0
    run_probs: list[float] = []

    def _flush(end_s: float) -> None:
        """Finish the open run if it is long enough to keep."""
        nonlocal current_midi, run_probs
        if current_midi is None:
            return
        duration = end_s - run_start_s
        if duration >= _MIN_NOTE_DURATION_S and run_probs:
            conf = float(np.mean(run_probs))
            notes.append(
                NoteEvent(
                    midi=current_midi,
                    start_s=run_start_s,
                    end_s=end_s,
                    confidence=conf,
                )
            )
        current_midi = None
        run_probs = []

    for i, hz in enumerate(f0):
        is_voiced = bool(voiced_flag[i]) and np.isfinite(hz) and hz > 0
        if not is_voiced:
            # End of a note — approximate offset as this frame's time.
            _flush(float(times[i]))
            continue

        midi = int(round(float(librosa.hz_to_midi(hz))))
        prob = float(voiced_probs[i]) if np.isfinite(voiced_probs[i]) else 0.0

        if current_midi is None:
            current_midi = midi
            run_start_s = float(times[i])
            run_probs = [prob]
        elif midi == current_midi:
            run_probs.append(prob)
        else:
            # Pitch changed — close previous note at this frame boundary.
            _flush(float(times[i]))
            current_midi = midi
            run_start_s = float(times[i])
            run_probs = [prob]

    # Close a note that runs to the end of the buffer.
    if current_midi is not None and len(times) > 0:
        end_s = float(times[-1]) + hop_s
        _flush(end_s)

    return notes
