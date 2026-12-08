"""Smoke tests for the CLI entry point.

Checks the no-arg banner and that WAV/MP3 fixtures print load info.
"""

from __future__ import annotations

from pathlib import Path

from fl_chord_key.__main__ import main


def test_main_without_audio_prints_version_and_exits_zero(capsys):
    """With no args, print status to stdout and exit successfully (0)."""
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "fl-chord-key 0.1.0" in out
    assert "Usage:" in out


def test_main_with_fixture_wav_prints_load_summary(sine_a4_wav: Path, capsys):
    """Passing the WAV fixture should load it, extract notes, and print info."""
    assert main([str(sine_a4_wav)]) == 0
    out = capsys.readouterr().out
    assert "Loaded:" in out
    assert "22050" in out
    assert "duration" in out.lower()
    assert "Melody notes" in out
    # A4 sine → MIDI 69 should appear in the note list.
    assert "MIDI  69" in out or "MIDI 69" in out


def test_main_with_fixture_mp3_prints_load_summary(sine_a4_mp3: Path, capsys):
    """Passing the MP3 fixture should also load and print a summary."""
    assert main([str(sine_a4_mp3)]) == 0
    out = capsys.readouterr().out
    assert "Loaded:" in out
    assert "sine_a4.mp3" in out
    assert "duration" in out.lower()
    assert "Melody notes" in out


def test_main_with_missing_file_exits_nonzero(capsys):
    """Bad paths should fail with a clear error and exit code 1."""
    assert main(["missing_file_xyz.wav"]) == 1
    err = capsys.readouterr().err
    assert "Error:" in err
