"""Audio loading — first real pipeline stage.

Reads a sound file from disk and returns a simple in-memory buffer:
mono float samples + sample rate. Later stages (pitch, key, chords)
will consume this buffer instead of touching the file again.

WAV/FLAC/OGG use soundfile. MP3 is decoded with a bundled ffmpeg
binary from imageio-ffmpeg (no separate ffmpeg install required).
"""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

# Formats soundfile can decode directly.
_SOUNDFILE_SUFFIXES = {".wav", ".flac", ".ogg", ".oga"}
# MP3 needs a decoder — we use the ffmpeg that imageio-ffmpeg ships.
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

    Supported:
      - ``.wav`` / ``.flac`` / ``.ogg`` via soundfile
      - ``.mp3`` via bundled ffmpeg (imageio-ffmpeg)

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
    """Decode MP3 to WAV with bundled ffmpeg, then read like any other WAV.

    imageio-ffmpeg downloads/provides an ffmpeg binary for your platform,
    so users do not need to install ffmpeg themselves for MP3 support.
    """
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise AudioLoadError(
            "MP3 support needs the 'imageio-ffmpeg' package. "
            "Reinstall with: pip install -e ."
        ) from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    # Write a temporary WAV, then reuse the soundfile path (keeps one decode story).
    tmp_wav: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
            tmp_wav = handle.name

        # -y overwrite; -i input; copy decoded PCM into the temp wav.
        cmd = [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(path),
            tmp_wav,
        ]
        completed = subprocess.run(cmd, capture_output=True, check=False)
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", errors="replace").strip()
            raise AudioLoadError(
                f"Could not decode MP3: {path}"
                + (f" ({detail})" if detail else "")
            )

        return _read_with_soundfile(Path(tmp_wav))
    finally:
        if tmp_wav:
            Path(tmp_wav).unlink(missing_ok=True)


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
