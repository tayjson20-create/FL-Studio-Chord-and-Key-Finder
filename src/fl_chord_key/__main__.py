"""Command-line entry point for the app.

Running `python -m fl_chord_key` or the `fl-chord-key` script lands here.
Right now this only parses arguments and prints status. Later steps will
call into audio loading, key/scale detection, chord generation, and MIDI export.
"""

from __future__ import annotations

import argparse
import sys

from fl_chord_key import __version__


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
    # Optional for now: once audio loading exists, this becomes the main input.
    parser.add_argument(
        "audio",
        nargs="?",
        help="Path to an instrumental .wav / .mp3 (not wired up yet)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI.

    Args:
        argv: Argument list for tests; ``None`` means use real sys.argv.

    Returns:
        Process exit code — ``0`` success / status, ``1`` not-ready or error.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # No file yet: print a friendly status so `fl-chord-key` does something useful.
    if args.audio is None:
        print(f"fl-chord-key {__version__}")
        print("Next: audio load → melody notes → key/scale → chords → MIDI")
        print("Pass an audio path once loading is implemented.")
        return 0

    # File was passed, but the loader step is still on the roadmap.
    print(
        f"Audio path received: {args.audio}\n"
        "Loading is not implemented yet — see docs/roadmap.md.",
        file=sys.stderr,
    )
    return 1


# Allows: python -m fl_chord_key
if __name__ == "__main__":
    raise SystemExit(main())
