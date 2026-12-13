"""Command-line entry point for the app.

Running `python -m fl_chord_key` or the `fl-chord-key` script lands here.
Full analysis path today: load audio → melody notes → key/scale →
segments → diatonic chords → optional MIDI export for FL Studio.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fl_chord_key import __version__
from fl_chord_key.audio import AudioLoadError, load_audio
from fl_chord_key.chords import generate_progression, smooth_voice_leading
from fl_chord_key.key import detect_key
from fl_chord_key.midi_export import export_chords_midi
from fl_chord_key.pitch import extract_melody_notes
from fl_chord_key.scale import match_scale
from fl_chord_key.segment import segment_melody
from fl_chord_key.tempo import detect_bpm


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser (flags and positional args)."""
    parser = argparse.ArgumentParser(
        prog="fl-chord-key",
        description=(
            "Detect key/scale from an instrumental melody and generate "
            "fitting chord MIDI for FL Studio."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--bpm",
        type=float,
        default=None,
        help="Tempo for bar/half-bar segmentation and MIDI (default: auto-detect)",
    )
    parser.add_argument(
        "--grid",
        choices=("half_bar", "bar"),
        default="half_bar",
        help="Segmentation grid size (default: half_bar)",
    )
    # Separate flag + path so `--midi file.wav` does not steal the audio argument.
    parser.add_argument(
        "--midi",
        action="store_true",
        help="Write voiced chords to <audio>_chords.mid (or --midi-out path)",
    )
    parser.add_argument(
        "--midi-out",
        metavar="PATH",
        default=None,
        help="Explicit .mid output path (implies MIDI export)",
    )
    parser.add_argument(
        "audio",
        nargs="?",
        help="Path to an instrumental .wav / .mp3 (or .flac / .ogg)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI.

    Args:
        argv: Argument list for tests; ``None`` means use real sys.argv.

    Returns:
        Process exit code — ``0`` success / status, ``1`` on load errors.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # No file yet: print a friendly status so bare `fl-chord-key` is still useful.
    if args.audio is None:
        print(f"fl-chord-key {__version__}")
        print(
            "Usage: fl-chord-key [--bpm BPM] [--grid half_bar] "
            "[--midi] [--midi-out out.mid] path\\to\\loop.wav"
        )
        print("Loaded audio → melody notes → key/scale → segments → chords → MIDI")
        return 0

    # Pipeline stage 1: turn the file into a normalized mono buffer.
    try:
        buffer = load_audio(args.audio)
    except AudioLoadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Loaded: {buffer.path.name}")
    print(f"  sample rate : {buffer.sample_rate} Hz")
    print(f"  channels in : {buffer.source_channels} (analysis uses mono)")
    print(f"  samples     : {buffer.num_samples}")
    print(f"  duration    : {buffer.duration_seconds:.3f} s")

    # Pipeline stage 2: melody pitch → timed note events.
    notes = extract_melody_notes(buffer)
    print(f"Melody notes : {len(notes)}")
    if not notes:
        print("  (none detected — try a clearer pitched loop)")
    else:
        for note in notes:
            print(
                f"  {note.name:4}  MIDI {note.midi:3}  "
                f"{note.start_s:.3f}–{note.end_s:.3f}s  "
                f"conf={note.confidence:.2f}"
            )

    # Pipeline stage 3: tonic + major/minor from the note list.
    key = detect_key(notes)
    if key is None:
        print("Key          : (undetermined)")
    else:
        print(
            f"Key          : {key.label}  "
            f"(confidence={key.confidence:.2f}, corr={key.score:.3f})"
        )

    # Pipeline stage 3b: named scale (Dorian, pentatonic, …) + close alternatives.
    scale = match_scale(notes)
    if scale is None:
        print("Scale        : (undetermined)")
    else:
        print(
            f"Scale        : {scale.label}  "
            f"(confidence={scale.confidence:.2f}, corr={scale.score:.3f})"
        )
        if scale.alternatives:
            alt_txt = ", ".join(
                f"{a.label} ({a.score:.3f})" for a in scale.alternatives
            )
            print(f"Alternatives : {alt_txt}")

    # Pipeline stage 4a: tempo (auto or --bpm), then chop onto a 4/4 grid.
    if args.bpm is None:
        bpm = detect_bpm(buffer.samples, buffer.sample_rate)
        bpm_note = "auto"
    else:
        bpm = args.bpm
        bpm_note = "user"
    segments = segment_melody(notes, bpm=bpm, grid=args.grid)
    print(f"Segments     : {len(segments)} × {args.grid} @ {bpm:g} BPM ({bpm_note})")
    for seg in segments:
        midi_list = ",".join(str(n.midi) for n in seg.notes) or "-"
        print(
            f"  [{seg.index}] {seg.start_s:.3f}–{seg.end_s:.3f}s  "
            f"notes={len(seg.notes)} ({midi_list})"
        )

    # Pipeline stage 4b + 5: chords, voice-leading, optional MIDI file.
    progression = []
    if scale is None:
        print("Chords       : (need a scale match first)")
    else:
        progression = generate_progression(
            segments, tonic=scale.tonic, scale=scale.scale
        )
        progression = smooth_voice_leading(progression)
        if not progression:
            print("Chords       : (none)")
        else:
            labels = " → ".join(c.label for c in progression)
            print(f"Chords       : {labels}")
            for chord in progression:
                voicing = ",".join(str(m) for m in chord.voiced_midi) or "-"
                print(
                    f"  [{chord.segment_index}] {chord.label:6}  "
                    f"{chord.start_s:.3f}–{chord.end_s:.3f}s  "
                    f"midi=[{voicing}]"
                )

    want_midi = args.midi or args.midi_out is not None
    if want_midi:
        if not progression:
            print("MIDI         : skipped (no chords to export)", file=sys.stderr)
        else:
            midi_path = (
                Path(args.midi_out)
                if args.midi_out
                else buffer.path.with_name(f"{buffer.path.stem}_chords.mid")
            )
            written = export_chords_midi(progression, midi_path, bpm=bpm)
            print(f"MIDI         : wrote {written}")

    print("Core analysis path complete. Next roadmap: desktop sidecar UI.")
    return 0


# Allows: python -m fl_chord_key
if __name__ == "__main__":
    raise SystemExit(main())
