"""One-call analysis for the desktop UI — audio file in, display-ready results out.

Runs the same pipeline as the CLI (load → melody notes → key/scale →
segments → chords → voice-leading) and packs the answer into plain
dicts/lists so it can cross the pywebview bridge as JSON.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from fl_chord_key.audio import AudioLoadError, load_audio
from fl_chord_key.chords import ChordEvent, generate_progression, smooth_voice_leading
from fl_chord_key.key import detect_key
from fl_chord_key.midi_export import export_chords_midi
from fl_chord_key.pitch import extract_melody_notes
from fl_chord_key.scale import match_scale
from fl_chord_key.segment import segment_melody
from fl_chord_key.tempo import detect_bpm

SUPPORTED_EXTENSIONS = (".wav", ".mp3", ".flac", ".ogg")
GRIDS = ("half_bar", "bar")


class AnalysisError(Exception):
    """Analysis could not produce results (bad file, no melody, …).

    The message is written for the end user and shown in the window.
    """


@dataclass
class AnalysisResult:
    """Everything the sidecar shows, plus the chords needed for MIDI export."""

    path: Path
    bpm: float
    bpm_detected: bool
    grid: str
    duration_s: float
    note_count: int
    key_label: str | None
    scale_label: str
    scale_confidence: float
    alternatives: list[tuple[str, float]]
    progression: list[ChordEvent] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Plain-JSON form for JavaScript (no Paths or dataclasses)."""
        return {
            "ok": True,
            "fileName": self.path.name,
            "path": str(self.path),
            "bpm": self.bpm,
            "bpmDetected": self.bpm_detected,
            "grid": self.grid,
            "durationS": round(self.duration_s, 2),
            "noteCount": self.note_count,
            "key": self.key_label,
            "scale": self.scale_label,
            "confidence": round(self.scale_confidence, 2),
            "alternatives": [
                {"label": label, "score": round(score, 2)}
                for label, score in self.alternatives
            ],
            "chords": [
                {
                    "label": chord.label,
                    "start": round(chord.start_s, 2),
                    "end": round(chord.end_s, 2),
                }
                for chord in self.progression
            ],
        }


def _display_scale(tonic: str, scale: str) -> str:
    """Readable scale name, e.g. ``D Dorian`` or ``A Natural Minor``."""
    return f"{tonic} {scale.replace('_', ' ').title()}"


def analyze_file(
    path: str | Path,
    *,
    bpm: float | None = None,
    grid: str = "half_bar",
) -> AnalysisResult:
    """Analyze one instrumental loop and return what the sidecar displays.

    Args:
        path: Audio file (.wav, .mp3, .flac, .ogg).
        bpm: Tempo for bar / half-bar windows. ``None`` means estimate it
            from the audio (the UI does this on the first pass).
        grid: ``"half_bar"`` or ``"bar"`` — one chord per window.

    Raises:
        AnalysisError: With a short, user-facing reason when analysis fails.
    """
    audio_path = Path(path)
    if audio_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise AnalysisError("Use a .wav or .mp3 file")
    if grid not in GRIDS:
        raise AnalysisError(f"Unknown grid: {grid}")
    if bpm is not None and not 40 <= bpm <= 240:
        raise AnalysisError("BPM must be between 40 and 240")

    try:
        buffer = load_audio(audio_path)
    except AudioLoadError as exc:
        raise AnalysisError(str(exc)) from exc

    # Auto-detect when the caller did not pick a tempo (first drop in the UI).
    bpm_detected = bpm is None
    if bpm is None:
        bpm = detect_bpm(buffer.samples, buffer.sample_rate)

    notes = extract_melody_notes(buffer)
    if not notes:
        raise AnalysisError("No melody detected. Try a clearer, drum-free loop")

    key = detect_key(notes)
    scale = match_scale(notes)
    if scale is None:
        raise AnalysisError("Could not match a scale for this loop")

    segments = segment_melody(notes, bpm=bpm, grid=grid)
    progression = smooth_voice_leading(
        generate_progression(segments, tonic=scale.tonic, scale=scale.scale)
    )

    return AnalysisResult(
        path=buffer.path,
        bpm=bpm,
        bpm_detected=bpm_detected,
        grid=grid,
        duration_s=buffer.duration_seconds,
        note_count=len(notes),
        key_label=key.label if key else None,
        scale_label=_display_scale(scale.tonic, scale.scale),
        scale_confidence=scale.confidence,
        alternatives=[
            (_display_scale(alt.tonic, alt.scale), alt.score) for alt in scale.alternatives
        ],
        progression=progression,
    )


def export_result_midi(result: AnalysisResult) -> Path:
    """Write the result's chords to ``<audio name>_chords.mid`` next to the audio.

    Raises:
        AnalysisError: If there are no chords to export.
    """
    if not result.progression:
        raise AnalysisError("No chords to export")
    out_path = result.path.with_name(f"{result.path.stem}_chords.mid")
    return export_chords_midi(result.progression, out_path, bpm=result.bpm)
