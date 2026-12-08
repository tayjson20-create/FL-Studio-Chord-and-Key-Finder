"""CLI entry point. Pipeline stages land here one step at a time."""

from __future__ import annotations

import argparse
import sys

from fl_chord_key import __version__


def build_parser() -> argparse.ArgumentParser:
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
        help="Path to an instrumental .wav / .mp3 (not wired up yet)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.audio is None:
        print(f"fl-chord-key {__version__}")
        print("Next: audio load → melody notes → key/scale → chords → MIDI")
        print("Pass an audio path once loading is implemented.")
        return 0

    print(
        f"Audio path received: {args.audio}\n"
        "Loading is not implemented yet — see docs/roadmap.md.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
