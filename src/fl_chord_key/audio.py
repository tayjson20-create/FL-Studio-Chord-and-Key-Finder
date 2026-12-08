"""Audio loading — first real pipeline stage.

Reads a sound file from disk and returns a simple in-memory buffer:
mono float samples + sample rate. Later stages (pitch, key, chords)
will consume this buffer instead of touching the file again.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

# Formats soundfile can decode without extra tools (ffmpeg).
_SOUNDFILE_SUFFIXES = {".wav", ".flac", ".ogg", ".oga"}
# MP3 usually needs an extra decoder (we try librosa → ffmpeg).
_MP3_SUFFIXES = {".mp3"}


@dataclass(frozen=True)
class AudioBuffer:
    """Normalized mono audio ready for analysis.

    Attributes:
        samples: 1-D float32 array in roughly [-1, 1], peak-normalized.
        sample_rate: Samples per second (e.g. 44100).
        path: File we loaded from (handy for messages / debugging).
        source_channels: Channel count in the original file (1=mono, 2=stereo…).
    """

    samples: np.ndarray
    sample_rate: int
    path: Path
    source_channels: int

    @property
    def duration_seconds(self) -> float:
        """Length of the clip in seconds."""
        if self.sample_rate <= 0:
            return 0.0
        return float(len(self.samples) / self.sample_rate)

    @property
    def num_samples(self) -> int:
        """How many mono samples are in the buffer."""
        return int(self.samples.shape[0])


class AudioLoadError(Exception):
    """Raised when a file cannot be loaded or decoded."""


def load_audio(path: str | Path) -> AudioBuffer:
    """Load an audio file into a normalized mono buffer.

    Supported today:
      - ``.wav`` / ``.flac`` / ``.ogg`` via soundfile
      - ``.mp3`` via librosa (needs librosa + usually ffmpeg on your PATH)

    Steps:
      1. Read the file.
      2. Mix stereo (or multi-channel) down to one mono channel.
      3. Peak-normalize so the loudest sample has absolute value 1.
    """
    audio_path = Path(path).expanduser().resolve()
    if not audio_path.is_file():
        raise AudioLoadError(f"File not found: {audio_path}")

    suffix = audio_path.suffix.lower()
    if suffix in _SOUNDFILE_SUFFIXES:
        samples, sample_rate = _read_with_soundfile(audio_path)
    elif suffix in _MP3_SUFFIXES:
        samples, sample_rate = _read_mp3(audio_path)
    else:
        raise AudioLoadError(
            f"Unsupported format '{suffix}'. Use .wav, .flac, .ogg, or .mp3."
        )

    source_channels = 1 if samples.ndim == 1 else int(samples.shape[1])
    mono = _to_mono(samples)
    normalized = _peak_normalize(mono)

    return AudioBuffer(
        samples=normalized.astype(np.float32, copy=False),
        sample_rate=int(sample_rate),
        path=audio_path,
        source_channels=source_channels,
    )


def _read_with_soundfile(path: Path) -> tuple[np.ndarray, int]:
    """Read wav/flac/ogg with the soundfile library."""
    try:
        data, sample_rate = sf.read(path, always_2d=False, dtype="float32")
    except Exception as exc:  # soundfile raises various backend errors
        raise AudioLoadError(f"Could not read audio file: {path}") from exc
    return np.asarray(data), int(sample_rate)


def _read_mp3(path: Path) -> tuple[np.ndarray, int]:
    """Read mp3 through librosa (uses ffmpeg under the hood when available)."""
    try:
        import librosa
    except ImportError as exc:
        raise AudioLoadError(
            "MP3 support needs the optional 'librosa' package "
            "(and usually ffmpeg installed on your system). "
            "Prefer a .wav file for now, or: pip install librosa"
        ) from exc

    try:
        # sr=None keeps the file's original sample rate; mono=False keeps
        # channels so we can record source_channels, then we mono ourselves.
        data, sample_rate = librosa.load(path, sr=None, mono=False)
    except Exception as exc:
        raise AudioLoadError(
            f"Could not decode MP3 (is ffmpeg installed?): {path}"
        ) from exc

    # librosa returns shape (n,) for mono or (channels, n) for multi-channel.
    if data.ndim == 2:
        data = data.T  # → (n, channels) to match soundfile layout
    return np.asarray(data, dtype=np.float32), int(sample_rate)


def _to_mono(samples: np.ndarray) -> np.ndarray:
    """Average all channels into one. Melody analysis works on a single stream."""
    if samples.ndim == 1:
        return samples
    if samples.ndim == 2:
        # Axis 0 = time, axis 1 = channels (soundfile-style).
        return np.mean(samples, axis=1)
    raise AudioLoadError(f"Unexpected sample array shape: {samples.shape}")


def _peak_normalize(samples: np.ndarray) -> np.ndarray:
    """Scale so the loudest peak is 1.0 (silence stays all zeros)."""
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak <= 0.0:
        return samples
    return samples / peak
