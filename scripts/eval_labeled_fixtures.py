"""Run the analysis pipeline on labeled fixtures and score key/scale accuracy.

Reads fixtures/labeled/labels.json, analyzes each WAV with the same path the
CLI uses, and prints a small report. Chord labels on synthetic files are
compared loosely (root + quality family); real stems only score key/scale.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fl_chord_key.audio import load_audio
from fl_chord_key.chords import generate_progression, smooth_voice_leading
from fl_chord_key.key import detect_key
from fl_chord_key.pitch import extract_melody_notes
from fl_chord_key.scale import match_scale
from fl_chord_key.segment import segment_melody

LABELS = ROOT / "fixtures" / "labeled" / "labels.json"


def _chord_family(label: str) -> str:
    """Collapse chord labels to a comparable root+quality family.

    Examples: ``Am7`` → ``Am``, ``Cmaj7`` → ``C``, ``G7`` → ``G``.
    """
    text = label.strip()
    # Strip common seventh / extension suffixes first.
    for suffix in ("maj7", "min7", "m7", "7", "maj", "min"):
        if text.endswith(suffix) and len(text) > len(suffix):
            text = text[: -len(suffix)]
            if suffix.startswith("m") and suffix != "maj" and suffix != "maj7":
                text += "m"
            break
    # Normalize "Amin" style leftovers.
    text = text.replace("min", "m")
    if text.endswith("m") and len(text) > 1:
        return text
    return text


def score_fixture(entry: dict) -> dict:
    """Analyze one labeled file and return a result dict for the report."""
    path = ROOT / "fixtures" / "labeled" / entry["file"]
    buffer = load_audio(path)
    notes = extract_melody_notes(buffer)
    key = detect_key(notes)
    scale = match_scale(notes)

    bpm = float(entry["bpm"])
    segments = segment_melody(notes, bpm=bpm, grid="half_bar")
    chords: list[str] = []
    if scale is not None:
        progression = generate_progression(
            segments, tonic=scale.tonic, scale=scale.scale
        )
        progression = smooth_voice_leading(progression)
        chords = [c.label for c in progression]

    expect_tonic = entry["tonic"]
    expect_scale = entry["scale"]
    got_tonic = scale.tonic if scale else None
    got_scale = scale.scale if scale else None
    # Aeolian is the same pitch set as natural minor — pack pages use both words.
    scale_ok = got_tonic == expect_tonic and got_scale == expect_scale
    key_ok = key is not None and key.tonic == expect_tonic

    # Also count a soft hit when the labeled scale appears in the winner or alts.
    candidate_labels = []
    if scale is not None:
        candidate_labels = [scale.label] + [a.label for a in scale.alternatives]
    expect_label = f"{expect_tonic} {expect_scale.replace('_', ' ')}"
    in_candidates = expect_label in candidate_labels

    expected_chords = entry.get("expected_chords_half_bar") or []
    chord_hits = 0
    if expected_chords and chords:
        pairs = zip(expected_chords, chords)
        chord_hits = sum(
            1 for exp, got in pairs if _chord_family(exp) == _chord_family(got)
        )

    return {
        "file": entry["file"],
        "kind": entry["kind"],
        "notes": len(notes),
        "expect": expect_label,
        "got_key": key.label if key else None,
        "got_scale": scale.label if scale else None,
        "scale_conf": round(scale.confidence, 3) if scale else None,
        "alts": [a.label for a in scale.alternatives] if scale else [],
        "key_ok": key_ok,
        "scale_ok": scale_ok,
        "in_candidates": in_candidates,
        "chords": chords,
        "expected_chords": expected_chords,
        "chord_hits": chord_hits,
        "chord_total": len(expected_chords),
    }


def main() -> int:
    """Load the manifest, score every present WAV, print a readable table."""
    data = json.loads(LABELS.read_text(encoding="utf-8"))
    rows = [score_fixture(entry) for entry in data["fixtures"]]

    print("Labeled fixture evaluation")
    print("=" * 72)
    scale_hits = key_hits = soft_hits = 0
    for row in rows:
        scale_hits += int(row["scale_ok"])
        key_hits += int(row["key_ok"])
        soft_hits += int(row["in_candidates"])
        mark = "PASS" if row["scale_ok"] else ("SOFT" if row["in_candidates"] else "MISS")
        print(f"\n[{mark}] {row['file']}  ({row['kind']})")
        print(f"  notes      : {row['notes']}")
        print(f"  expected  : {row['expect']}")
        print(f"  key       : {row['got_key']}  (tonic match={row['key_ok']})")
        print(
            f"  scale     : {row['got_scale']}  "
            f"conf={row['scale_conf']}  alts={row['alts']}"
        )
        print(f"  in alts   : {row['in_candidates']}")
        if row["chords"]:
            print(f"  chords    : {' → '.join(row['chords'])}")
        if row["chord_total"]:
            print(
                f"  chord hit : {row['chord_hits']}/{row['chord_total']} "
                f"(family match vs expected half-bar labels)"
            )

    n = len(rows)
    print("\n" + "=" * 72)
    print(f"Key tonic accuracy     : {key_hits}/{n}")
    print(f"Scale top-1 accuracy   : {scale_hits}/{n}")
    print(f"Scale in top+alts      : {soft_hits}/{n}")
    synth = [r for r in rows if r["kind"] == "synthetic" and r["chord_total"]]
    if synth:
        hits = sum(r["chord_hits"] for r in synth)
        total = sum(r["chord_total"] for r in synth)
        print(f"Synthetic chord hit    : {hits}/{total} (family match)")
    # Soft pass is the useful bar for mode-ambiguous real loops.
    return 0 if soft_hits == n else 1


if __name__ == "__main__":
    raise SystemExit(main())
