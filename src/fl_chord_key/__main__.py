"""Command-line entry point for the app.

Running `python -m fl_chord_key` or the `fl-chord-key` script lands here.
Today it can load an audio file and print basic info. Later steps will
add pitch → key/scale → chords → MIDI on top of that buffer.
"""

from __future__ import annotations

import argparse
import sys

from fl_chord_key import __version__
from fl_chord_key.audio import AudioLoadError, load_audio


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
        print("Usage: fl-chord-key path\\to\\loop.wav")
        print("Loaded audio → (next) melody notes → key/scale → chords → MIDI")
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
    print("Next step on the roadmap: melody pitch extraction.")
    return 0


# Allows: python -m fl_chord_key
if __name__ == "__main__":
    raise SystemExit(main())
