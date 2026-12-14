"""Build synthetic labeled melody WAVs for accuracy checks.

These are not "songs" — just clear sine melodies with known tonic/scale/BPM
so we can score the pipeline against ground truth. Real third-party loops
live beside them under fixtures/labeled/ (see labels.json).
"""

from __future__ import annotations

import json
import math
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "fixtures" / "labeled"
SR = 22050


def midi_to_hz(midi: int) -> float:
    """Convert MIDI note number to frequency in Hz (A4 = 69 = 440 Hz)."""
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def write_melody_wav(
    path: Path,
    *,
    notes: list[tuple[int, float]],
    bpm: float,
) -> float:
    """Write a mono 16-bit WAV of successive sine notes.

    Each item in ``notes`` is (midi, beats). Soft attack/release avoid clicks
    that confuse pitch trackers. Returns total duration in seconds.
    """
    beat_s = 60.0 / bpm
    samples: list[float] = []
    for midi, beats in notes:
        n = max(1, int(beats * beat_s * SR))
        freq = midi_to_hz(midi)
        # ~8 ms fade in/out so note edges are not hard discontinuities.
        fade = min(int(0.008 * SR), n // 4)
        for i in range(n):
            env = 1.0
            if i < fade:
                env = i / fade
            elif i >= n - fade:
                env = (n - i) / fade
            samples.append(0.35 * env * math.sin(2 * math.pi * freq * (i / SR)))

    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        frames = bytearray()
        for value in samples:
            frames.extend(int(max(-1.0, min(1.0, value)) * 30000).to_bytes(2, "little", signed=True))
        wav.writeframes(frames)
    return len(samples) / SR


def main() -> None:
    """Create synthetic loops and refresh labels.json for all labeled fixtures."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Clear stepwise melodies: mostly scale tones + strong tonic emphasis.
    # Chord expectations follow the diatonic colors those melody windows imply.
    synth = [
        {
            "file": "synth_c_major.wav",
            "kind": "synthetic",
            "tonic": "C",
            "scale": "major",
            "bpm": 120,
            "license": "CC0-1.0 (generated for this repo)",
            "source": "scripts/build_labeled_fixtures.py",
            "credit": "TrackTurn fixtures",
            "expected_chords_half_bar": ["C", "G", "Am", "F"],
            "notes": [
                # I window: C E G C
                (60, 0.5), (64, 0.5), (67, 0.5), (72, 0.5),
                # V window: G B D G
                (67, 0.5), (71, 0.5), (74, 0.5), (67, 0.5),
                # vi window: A C E A
                (69, 0.5), (72, 0.5), (76, 0.5), (69, 0.5),
                # IV window: F A C F
                (65, 0.5), (69, 0.5), (72, 0.5), (65, 0.5),
            ],
        },
        {
            "file": "synth_a_natural_minor.wav",
            "kind": "synthetic",
            "tonic": "A",
            "scale": "natural_minor",
            "bpm": 100,
            "license": "CC0-1.0 (generated for this repo)",
            "source": "scripts/build_labeled_fixtures.py",
            "credit": "TrackTurn fixtures",
            "expected_chords_half_bar": ["Am", "Dm", "Am", "Am"],
            # Lean on F (flat-6) so natural minor beats minor pentatonic / Dorian.
            "notes": [
                (57, 0.5), (60, 0.5), (64, 0.5), (57, 0.5),
                (62, 0.5), (65, 0.5), (65, 0.5), (69, 0.5),  # D F F A — flat-6 color
                (64, 0.5), (67, 0.5), (65, 0.5), (64, 0.5),  # E G F E
                (57, 0.5), (60, 0.5), (65, 0.5), (57, 0.5),  # A C F A
            ],
        },
        {
            "file": "synth_d_dorian.wav",
            "kind": "synthetic",
            "tonic": "D",
            "scale": "dorian",
            "bpm": 110,
            "license": "CC0-1.0 (generated for this repo)",
            "source": "scripts/build_labeled_fixtures.py",
            "credit": "TrackTurn fixtures",
            # Classic Dorian color: Dm → G; natural 6 (B) is the mode giveaway.
            "expected_chords_half_bar": ["Dm", "G", "Dm", "G"],
            "notes": [
                (62, 0.5), (65, 0.5), (69, 0.5), (62, 0.5),
                (67, 0.5), (71, 0.5), (74, 0.5), (71, 0.5),  # G B D B
                (62, 0.5), (64, 0.5), (65, 0.5), (69, 0.5),  # D E F A
                (67, 0.5), (71, 0.5), (69, 0.5), (62, 0.5),  # G B A D
            ],
        },
    ]

    entries: list[dict] = []
    for item in synth:
        path = OUT_DIR / item["file"]
        duration = write_melody_wav(path, notes=item["notes"], bpm=item["bpm"])
        entries.append(
            {
                "file": item["file"],
                "kind": item["kind"],
                "tonic": item["tonic"],
                "scale": item["scale"],
                "bpm": item["bpm"],
                "duration_s": round(duration, 3),
                "license": item["license"],
                "source": item["source"],
                "credit": item["credit"],
                "expected_chords_half_bar": item["expected_chords_half_bar"],
                "notes": "Ground-truth synthetic sine melody",
            }
        )
        print(f"wrote {path.name} ({duration:.2f}s)")

    # Real third-party lead stems (downloaded separately; labels from pack pages).
    real = [
        {
            "file": "arcade_a_aeolian_lead.wav",
            "kind": "real_lead_stem",
            "tonic": "A",
            "scale": "natural_minor",
            "bpm": 152,
            "license": "CC0-1.0",
            "source": "https://www.colorosse.com/assets/audio/music/arcade-music-loop",
            "credit": "Colorosse (Oğuzhan Girgin)",
            "notes": "Arcade lead stem; pack label A Aeolian (= natural minor)",
        },
        {
            "file": "vellum_g_mixolydian_lead.wav",
            "kind": "real_lead_stem",
            "tonic": "G",
            "scale": "mixolydian",
            "bpm": 128,
            "license": "CC0-1.0",
            "source": "https://www.colorosse.com/assets/audio/music/vellum-music-loop",
            "credit": "Colorosse (Oğuzhan Girgin)",
            "notes": "Vellum lead stem; pack label G Mixolydian",
        },
        {
            "file": "rust_d_dorian_lead.wav",
            "kind": "real_lead_stem",
            "tonic": "D",
            "scale": "dorian",
            "bpm": 108,
            "license": "CC-BY-4.0",
            "source": "https://www.colorosse.com/assets/audio/music/rust-music-loop",
            "credit": "Colorosse (Oğuzhan Girgin)",
            "notes": "Rust lead stem; pack label D Dorian — attribute Colorosse",
        },
    ]
    for item in real:
        path = OUT_DIR / item["file"]
        if not path.is_file():
            print(f"skip missing real sample: {item['file']}")
            continue
        entries.append(item)
        print(f"labeled {item['file']}")

    manifest = {
        "description": (
            "Labeled melody fixtures for TrackTurn accuracy checks. "
            "Synthetic files have exact ground truth; real stems use pack labels."
        ),
        "fixtures": entries,
    }
    manifest_path = OUT_DIR / "labels.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {manifest_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
