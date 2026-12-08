"""Shared pytest helpers and audio fixtures.

Builds tiny WAV/MP3 tones on disk so tests do not need a real song file.
MP3 is created from the WAV with the same bundled ffmpeg the app uses.
"""

from __future__ import annotations

import math
import struct
import subprocess
import wave
from pathlib import Path

import pytest

# Repo-root / fixtures — short A4 (440 Hz) tones for loader tests.
FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"
SINE_A4_WAV = FIXTURES_DIR / "sine_a4.wav"
SINE_A4_MP3 = FIXTURES_DIR / "sine_a4.mp3"


def _write_sine_wav(
    path: Path,
    *,
    seconds: float = 0.25,
    sample_rate: int = 22050,
    freq_hz: float = 440.0,
    channels: int = 1,
) -> None:
    """Write a minimal 16-bit PCM WAV (mono or stereo).

    Stereo writes the same sine on left and right so mixdown tests are easy.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    num_frames = int(seconds * sample_rate)
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)  # 2 bytes = 16-bit samples
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_frames):
            t = i / sample_rate
            value = int(16000 * math.sin(2 * math.pi * freq_hz * t))
            sample = struct.pack("<h", value)
            # Duplicate the sample once per channel (mono=1, stereo=2, …).
            for _ in range(channels):
                frames.extend(sample)
        wav_file.writeframes(frames)


def _wav_to_mp3(wav_path: Path, mp3_path: Path) -> None:
    """Encode WAV → MP3 with bundled ffmpeg so MP3 tests stay self-contained."""
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(wav_path),
        str(mp3_path),
    ]
    completed = subprocess.run(cmd, capture_output=True, check=False)
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Failed to create MP3 fixture: {detail}")


@pytest.fixture(scope="session")
def sine_a4_wav() -> Path:
    """Ensure the mono A4 WAV fixture exists and return its path."""
    if not SINE_A4_WAV.is_file():
        _write_sine_wav(SINE_A4_WAV)
    return SINE_A4_WAV


@pytest.fixture(scope="session")
def sine_a4_mp3(sine_a4_wav: Path) -> Path:
    """Ensure an MP3 version of the A4 sine exists (built from the WAV)."""
    if not SINE_A4_MP3.is_file():
        _wav_to_mp3(sine_a4_wav, SINE_A4_MP3)
    return SINE_A4_MP3


@pytest.fixture
def stereo_sine_wav(tmp_path: Path) -> Path:
    """Per-test stereo WAV (same tone L/R) for mono-mixdown checks."""
    path = tmp_path / "stereo_sine.wav"
    _write_sine_wav(path, channels=2, seconds=0.2)
    return path


@pytest.fixture
def quiet_sine_wav(tmp_path: Path) -> Path:
    """Quieter sine so we can prove peak-normalize scales it up to ~1.0."""
    path = tmp_path / "quiet_sine.wav"
    # Write with a small amplitude by hand (reuse helper scale would be 16000;
    # build a softer file here for a clear normalize check).
    sample_rate = 22050
    seconds = 0.2
    freq_hz = 440.0
    num_frames = int(seconds * sample_rate)
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_frames):
            t = i / sample_rate
            # ~1/10 of full-ish scale → after load, peak normalize should hit 1.
            value = int(1500 * math.sin(2 * math.pi * freq_hz * t))
            frames.extend(struct.pack("<h", value))
        wav_file.writeframes(frames)
    return path
