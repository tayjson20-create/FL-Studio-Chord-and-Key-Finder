"""Shared pytest helpers.

Creates a tiny sine-wave .wav fixture on disk so tests (and you) do not
need to supply a real song file for the audio-loading step.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import pytest

# Repo-root / fixtures / sine_a4.wav — a short A4 (440 Hz) tone.
FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"
SINE_A4_WAV = FIXTURES_DIR / "sine_a4.wav"


def _write_sine_wav(
    path: Path,
    *,
    seconds: float = 0.25,
    sample_rate: int = 22050,
    freq_hz: float = 440.0,
) -> None:
    """Write a minimal mono 16-bit PCM WAV (no extra libraries needed)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    num_samples = int(seconds * sample_rate)
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)  # 2 bytes = 16-bit samples
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            # Simple sine: y = sin(2π f t), scaled into 16-bit int range.
            t = i / sample_rate
            value = int(16000 * math.sin(2 * math.pi * freq_hz * t))
            frames.extend(struct.pack("<h", value))
        wav_file.writeframes(frames)


@pytest.fixture(scope="session")
def sine_a4_wav() -> Path:
    """Ensure the A4 sine fixture exists and return its path."""
    if not SINE_A4_WAV.is_file():
        _write_sine_wav(SINE_A4_WAV)
    return SINE_A4_WAV
