"""One-call analysis for the desktop UI — audio file in, display-ready results out.

Runs the same pipeline as the CLI (load → melody notes → key/scale →
segments → chords → voice-leading) and packs the answer into plain
dicts/lists so it can cross the pywebview bridge as JSON.

A melody alone often fits several related scales (G Mixolydian and
D Dorian share every note). So the producer can pick one of the close
alternatives, and the chords are rebuilt in that scale.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from fl_chord_key.audio import AudioLoadError, load_audio
from fl_chord_key.chords import ChordEvent, generate_progression, smooth_voice_leading
from fl_chord_key.key import detect_key
from fl_chord_key.midi_export import export_chords_midi
from fl_chord_key.pitch import extract_melody_notes
from fl_chord_key.scale import ScaleGuess, is_known_scale, match_scale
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
    """Everything the sidecar shows, plus the chords needed for MIDI export.

    ``tonic`` / ``scale`` are the scale the chords were built in. When
    ``user_picked`` is True that came from the producer, and
    ``scale_confidence`` still describes the detector's own top pick.
    ``alternatives`` always lists the other candidates — including the
    detector's top pick after a manual choice, so switching back is easy.
    """

    path: Path
    bpm: float
    bpm_detected: bool
    grid: str
    duration_s: float
    note_count: int
    key_label: str | None
    tonic: str
    scale: str
    scale_confidence: float
    user_picked: bool
    alternatives: list[ScaleGuess]
    progression: list[ChordEvent] = field(default_factory=list)

    @property
    def scale_label(self) -> str:
        """Readable scale name, e.g. ``D Dorian``."""
        return _display_scale(self.tonic, self.scale)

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
            # Raw ids so the UI can send a pick back to analyze().
            "tonic": self.tonic,
            "scaleId": self.scale,
            "userPicked": self.user_picked,
            "confidence": round(self.scale_confidence, 2),
            "alternatives": [
                {
                    "label": _display_scale(alt.tonic, alt.scale),
                    "score": round(alt.score, 2),
                    "tonic": alt.tonic,
                    "scaleId": alt.scale,
                }
                for alt in self.alternatives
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
    scale_choice: tuple[str, str] | None = None,
) -> AnalysisResult:
    """Analyze one instrumental loop and return what the sidecar displays.

    Args:
        path: Audio file (.wav, .mp3, .flac, .ogg).
        bpm: Tempo for bar / half-bar windows. ``None`` means estimate it
            from the audio (the UI does this on the first pass).
        grid: ``"half_bar"`` or ``"bar"`` — one chord per window.
        scale_choice: Optional ``(tonic, scale_id)`` the producer picked,
            e.g. ``("G", "mixolydian")``. Chords are built in this scale
            instead of the detector's top pick.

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
    if scale_choice is not None and not is_known_scale(*scale_choice):
        raise AnalysisError("Unknown scale choice")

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
    detected = match_scale(notes)
    if detected is None:
        raise AnalysisError("Could not match a scale for this loop")

    # Every candidate the detector found close: its top pick, then alternatives.
    candidates = [
        ScaleGuess(tonic=detected.tonic, scale=detected.scale, score=detected.score),
        *detected.alternatives,
    ]
    tonic, scale = scale_choice or (detected.tonic, detected.scale)
    user_picked = scale_choice is not None and scale_choice != (detected.tonic, detected.scale)
    others = [c for c in candidates if (c.tonic, c.scale) != (tonic, scale)]

    segments = segment_melody(notes, bpm=bpm, grid=grid)
    progression = smooth_voice_leading(generate_progression(segments, tonic=tonic, scale=scale))

    return AnalysisResult(
        path=buffer.path,
        bpm=bpm,
        bpm_detected=bpm_detected,
        grid=grid,
        duration_s=buffer.duration_seconds,
        note_count=len(notes),
        key_label=key.label if key else None,
        tonic=tonic,
        scale=scale,
        scale_confidence=detected.confidence,
        user_picked=user_picked,
        alternatives=others,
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
