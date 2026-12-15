"""Tests for the one-call analysis used by the desktop window.

Builds a short C-major arpeggio WAV in a temp folder so the test needs no
downloaded samples, then checks the JSON-ready result and MIDI export.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

import pytest

from fl_chord_key.analysis import AnalysisError, analyze_file, export_result_midi


def _write_arpeggio(path: Path, midis: list[int], *, note_s: float = 0.25, sr: int = 22050) -> None:
    """Write a mono WAV of back-to-back sine notes (soft edges avoid clicks)."""
    frames = bytearray()
    for midi in midis:
        freq = 440.0 * 2 ** ((midi - 69) / 12)
        n = int(note_s * sr)
        fade = int(0.008 * sr)
        for i in range(n):
            env = min(1.0, i / fade, (n - i) / fade)
            frames.extend(struct.pack("<h", int(12000 * env * math.sin(2 * math.pi * freq * i / sr))))
    with wave.open(str(path), "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sr)
        wav.writeframes(frames)


@pytest.fixture
def c_major_loop(tmp_path: Path) -> Path:
    """Two bars of C-E-G-C arpeggios at 120 BPM (eighth notes)."""
    path = tmp_path / "c_major_loop.wav"
    _write_arpeggio(path, [60, 64, 67, 72] * 4)
    return path


def test_analyze_file_returns_display_ready_dict(c_major_loop: Path) -> None:
    """A clear C-major melody yields a C scale, chords, and JSON-safe fields."""
    result = analyze_file(c_major_loop, bpm=120, grid="half_bar")
    data = result.to_dict()

    assert data["ok"] is True
    assert data["fileName"] == "c_major_loop.wav"
    assert data["bpm"] == 120
    assert data["bpmDetected"] is False
    assert data["scale"].startswith("C ")
    assert 0.0 <= data["confidence"] <= 1.0
    assert data["chords"], "expected at least one chord"
    assert {"label", "start", "end"} <= set(data["chords"][0])


def test_analyze_file_auto_detects_bpm_when_omitted(c_major_loop: Path) -> None:
    """Omitting bpm runs tempo detection and flags bpmDetected in the JSON."""
    result = analyze_file(c_major_loop, bpm=None)
    data = result.to_dict()
    assert data["bpmDetected"] is True
    assert 40 <= data["bpm"] <= 240


def test_unsupported_extension_is_a_friendly_error(tmp_path: Path) -> None:
    """Non-audio files fail with a message the window can show as-is."""
    bad = tmp_path / "notes.txt"
    bad.write_text("not audio")
    with pytest.raises(AnalysisError, match="wav or .mp3"):
        analyze_file(bad)


def test_alternatives_carry_ids_the_ui_can_send_back(c_major_loop: Path) -> None:
    """Each alternative includes raw tonic + scale ids, not just a display label."""
    data = analyze_file(c_major_loop, bpm=120).to_dict()
    assert data["userPicked"] is False
    assert data["alternatives"], "a plain arpeggio should fit several scales"
    assert {"label", "score", "tonic", "scaleId"} <= set(data["alternatives"][0])


def test_picking_an_alternative_rebuilds_chords_in_that_scale(c_major_loop: Path) -> None:
    """Choosing A natural minor re-roots the result; the old top pick stays listed."""
    detected = analyze_file(c_major_loop, bpm=120)
    picked = analyze_file(c_major_loop, bpm=120, scale_choice=("A", "natural_minor"))

    assert picked.scale_label == "A Natural Minor"
    assert picked.user_picked is True
    # Switching back must be one click away.
    assert (detected.tonic, detected.scale) in [
        (alt.tonic, alt.scale) for alt in picked.alternatives
    ]
    # The chosen scale is not repeated in its own alternatives.
    assert ("A", "natural_minor") not in [(a.tonic, a.scale) for a in picked.alternatives]


def test_unknown_scale_choice_is_a_friendly_error(c_major_loop: Path) -> None:
    """A bad pick from the UI fails clearly instead of building nonsense chords."""
    with pytest.raises(AnalysisError, match="Unknown scale"):
        analyze_file(c_major_loop, scale_choice=("H", "major"))


def test_export_writes_mid_next_to_audio(c_major_loop: Path) -> None:
    """Export MIDI drops `<name>_chords.mid` beside the analyzed sample."""
    result = analyze_file(c_major_loop)
    out = export_result_midi(result)
    assert out == c_major_loop.with_name("c_major_loop_chords.mid")
    assert out.is_file() and out.stat().st_size > 0
