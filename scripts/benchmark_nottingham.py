"""Large tonic benchmark: score the scale matcher on ~1,000 folk melodies.

The 6 labeled clips in fixtures/labeled/ are too few to tell a real
improvement from luck. This script downloads the cleaned Nottingham Music
Database (traditional folk tunes with written key signatures) and checks
how often ``match_scale`` picks the right tonic.

It reads melody notes straight from the dataset's MIDI files, so it tests
the key/scale logic only — not pitch extraction from audio.

The dataset is GPL-3 licensed, so it is downloaded into the gitignored
``.cache/`` folder on first run and never committed to this repo.
Source: https://github.com/jukedeck/nottingham-dataset

Run:  python scripts/benchmark_nottingham.py
"""

from __future__ import annotations

import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fl_chord_key.pitch import NoteEvent
from fl_chord_key.scale import match_scale

ZIP_URL = "https://github.com/jukedeck/nottingham-dataset/archive/refs/heads/master.zip"
CACHE_DIR = ROOT / ".cache" / "nottingham"
DATASET_DIR = CACHE_DIR / "nottingham-dataset-master"

# Our pitch-class names use sharps; ABC key signatures often use flats.
_FLAT_TO_SHARP = {"Bb": "A#", "Eb": "D#", "Ab": "G#", "Db": "C#", "Gb": "F#"}

# Scales that count as a "minor" answer when the label is a minor key.
_MINOR_FAMILY = {"natural_minor", "dorian", "harmonic_minor", "minor_pentatonic"}

# Very short tunes give the matcher too little to work with.
_MIN_NOTES = 8


def ensure_dataset() -> Path:
    """Download and unzip the dataset into .cache/ if it is not there yet."""
    if not DATASET_DIR.is_dir():
        print(f"downloading Nottingham dataset into {CACHE_DIR.relative_to(ROOT)} …")
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(ZIP_URL) as response:
            zipfile.ZipFile(io.BytesIO(response.read())).extractall(CACHE_DIR)
    return DATASET_DIR


def read_key_labels(dataset: Path) -> dict[str, tuple[str, bool]]:
    """Map each tune id (e.g. ``ashover12``) to ``(tonic, is_minor)``.

    Each ABC file holds many tunes. A tune starts with ``X:<number>`` and
    its key signature is the ``K:`` line, e.g. ``K:D`` or ``K:Am``.
    The MIDI files are named ``<abc file name><X number>.mid``.
    """
    labels: dict[str, tuple[str, bool]] = {}
    for abc_path in (dataset / "ABC_cleaned").glob("*.abc"):
        tune_number = None
        for line in abc_path.read_text(encoding="latin-1").splitlines():
            if line.startswith("X:"):
                tune_number = line[2:].strip()
            elif line.startswith("K:") and tune_number is not None:
                match = re.match(r"([A-G][b#]?)(m?)", line[2:].strip())
                if match:
                    tonic = _FLAT_TO_SHARP.get(match.group(1), match.group(1))
                    labels[f"{abc_path.stem}{tune_number}"] = (tonic, match.group(2) == "m")
                # Only the first K: line is the tune's main key.
                tune_number = None
    return labels


def read_melody_notes(midi_path: Path) -> list[NoteEvent]:
    """Turn a melody-only MIDI file into the same NoteEvents the app uses."""
    notes: list[NoteEvent] = []
    now = 0.0
    started: dict[int, float] = {}
    # Iterating a MidiFile yields messages with .time already in seconds.
    for msg in mido.MidiFile(midi_path):
        now += msg.time
        if msg.type == "note_on" and msg.velocity > 0:
            started[msg.note] = now
        elif msg.type in ("note_off", "note_on") and msg.note in started:
            # A note_on with velocity 0 also means "note off" in MIDI.
            start = started.pop(msg.note)
            if now - start > 0.03:
                notes.append(NoteEvent(midi=msg.note, start_s=start, end_s=now, confidence=1.0))
    return notes


def main() -> int:
    """Score every labeled tune and print tonic / tonic+major-minor accuracy."""
    dataset = ensure_dataset()
    labels = read_key_labels(dataset)

    total = tonic_hits = family_hits = 0
    for midi_path in sorted((dataset / "MIDI" / "melody").glob("*.mid")):
        label = labels.get(midi_path.stem)
        if label is None:
            continue
        notes = read_melody_notes(midi_path)
        if len(notes) < _MIN_NOTES:
            continue
        result = match_scale(notes)
        if result is None:
            continue

        tonic, is_minor = label
        total += 1
        if result.tonic == tonic:
            tonic_hits += 1
            # Labels are only major/minor, so compare the scale's family.
            if (result.scale in _MINOR_FAMILY) == is_minor:
                family_hits += 1

    print("Nottingham tonic benchmark")
    print(f"  tunes scored         : {total}")
    print(f"  tonic correct        : {tonic_hits}/{total} ({tonic_hits / total:.1%})")
    print(f"  tonic + major/minor  : {family_hits}/{total} ({family_hits / total:.1%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
