"""Melody pitch extraction — pipeline stage 2.

Takes a normalized mono AudioBuffer and returns timed note events
(MIDI number + start/end times). Default backend is librosa pYIN
(classical monophonic f0). Optional ``basic_pitch`` backend uses
Spotify Basic Pitch when you want multipitch transcription instead.

Downstream stages (key/scale, chords) consume these NoteEvents.
"""

from __future__ import annotations

import os
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import librosa
import numpy as np
import soundfile as sf

from fl_chord_key.audio import AudioBuffer

# Melody-ish pitch range: C2 (~65 Hz) through C7 (~2093 Hz).
_FMIN_HZ = float(librosa.note_to_hz("C2"))
_FMAX_HZ = float(librosa.note_to_hz("C7"))

# Drop tiny blips — shorter than this is usually noise / onset jitter.
_MIN_NOTE_DURATION_S = 0.045

PitchBackend = Literal["pyin", "basic_pitch"]

# Lazy-loaded Basic Pitch model (only if that backend is requested).
_BASIC_PITCH_MODEL = None


@dataclass(frozen=True)
class NoteEvent:
    """One melody note with timing.

    Attributes:
        midi: Nearest MIDI note number (A4 = 69 = 440 Hz).
        start_s: Note onset in seconds from the start of the buffer.
        end_s: Note offset in seconds.
        confidence: Mean voiced probability / model amplitude (0–1).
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


def extract_melody_notes(
    buffer: AudioBuffer,
    *,
    backend: PitchBackend = "pyin",
) -> list[NoteEvent]:
    """Estimate melody notes from a mono audio buffer.

    Args:
        buffer: Normalized mono audio.
        backend: ``\"pyin\"`` (default, monophonic) or ``\"basic_pitch\"``
            (Spotify multipitch; requires basic-pitch + ONNX installed).

    Returns an empty list for silence or buffers with no voiced frames.
    """
    if buffer.num_samples == 0:
        return []

    # Peak of near-silence stays ~0 after normalize; skip expensive work.
    if float(np.max(np.abs(buffer.samples))) < 1e-6:
        return []

    if backend == "pyin":
        return _extract_with_pyin(buffer)
    if backend == "basic_pitch":
        return _extract_with_basic_pitch(buffer)
    raise ValueError(f"Unknown pitch backend: {backend!r}")


def _extract_with_pyin(buffer: AudioBuffer) -> list[NoteEvent]:
    """Classical monophonic f0 → merge frames into NoteEvents."""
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


def _extract_with_basic_pitch(buffer: AudioBuffer) -> list[NoteEvent]:
    """Optional Spotify Basic Pitch backend (multipitch transcription)."""
    try:
        from basic_pitch.inference import predict
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "basic_pitch backend requires: "
            "pip install basic-pitch==0.4.0 --no-deps "
            "and onnxruntime / pretty-midi / resampy / mir-eval "
            "(see README)."
        ) from exc

    model = _get_basic_pitch_model()
    tmp_path: Path | None = None
    try:
        tmp_path = _write_temp_wav(buffer)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _model_output, _midi_data, note_events = predict(
                str(tmp_path),
                model,
                minimum_frequency=_FMIN_HZ,
                maximum_frequency=_FMAX_HZ,
            )
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    notes: list[NoteEvent] = []
    for start, end, pitch_midi, amplitude, _bends in note_events:
        start_s = float(start)
        end_s = float(end)
        if end_s - start_s < _MIN_NOTE_DURATION_S:
            continue
        notes.append(
            NoteEvent(
                midi=int(pitch_midi),
                start_s=start_s,
                end_s=end_s,
                confidence=float(np.clip(float(amplitude), 0.0, 1.0)),
            )
        )
    notes.sort(key=lambda n: (n.start_s, n.midi))
    return notes


def _get_basic_pitch_model():
    """Load the ICASSP 2022 Basic Pitch model once per process."""
    global _BASIC_PITCH_MODEL
    if _BASIC_PITCH_MODEL is None:
        from basic_pitch import ICASSP_2022_MODEL_PATH
        from basic_pitch.inference import Model

        _BASIC_PITCH_MODEL = Model(ICASSP_2022_MODEL_PATH)
    return _BASIC_PITCH_MODEL


def _write_temp_wav(buffer: AudioBuffer) -> Path:
    """Persist the analysis buffer for Basic Pitch's file-path API."""
    fd, name = tempfile.mkstemp(suffix=".wav", prefix="flck_pitch_")
    os.close(fd)
    path = Path(name)
    sf.write(path, buffer.samples, buffer.sample_rate)
    return path
