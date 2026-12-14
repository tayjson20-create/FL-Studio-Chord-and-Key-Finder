"""Accuracy floor on the labeled melody fixtures (key/scale stage).

Runs the real pipeline on the clips in ``fixtures/labeled/`` and locks in
today's accuracy, so a scoring change cannot quietly make things worse.
A missing clip is skipped rather than failed.

Each fixture has a floor:
  - ``top1``: the best scale guess must equal the label.
  - ``soft``: the label must at least appear in the best guess or its
    alternatives (real leads are often ambiguous between related modes).
  - ``known_miss``: not met today; marked xfail so a fix shows up as XPASS.

See docs/eval-labeled.md for the full write-up of each fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from fl_chord_key.audio import load_audio
from fl_chord_key.pitch import extract_melody_notes
from fl_chord_key.scale import match_scale

LABELED_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "labeled"

# (file, expected tonic, expected scale id, floor)
_CASES = [
    ("synth_c_major.wav", "C", "major", "top1"),
    ("synth_a_natural_minor.wav", "A", "natural_minor", "top1"),
    ("synth_d_dorian.wav", "D", "dorian", "top1"),
    ("arcade_a_aeolian_lead.wav", "A", "natural_minor", "soft"),
    ("vellum_g_mixolydian_lead.wav", "G", "mixolydian", "soft"),
    ("rust_d_dorian_lead.wav", "D", "dorian", "known_miss"),
]


def _params():
    """Turn the case table into pytest params, marking known misses xfail."""
    for file, tonic, scale, floor in _CASES:
        marks = []
        if floor == "known_miss":
            # Non-strict so a future improvement passes instead of erroring.
            marks.append(
                pytest.mark.xfail(
                    reason="Lead reads as F-centered; D dorian not in alternatives yet",
                    strict=False,
                )
            )
        yield pytest.param(file, tonic, scale, floor, id=file, marks=marks)


@pytest.mark.parametrize(("file", "tonic", "scale", "floor"), list(_params()))
def test_labeled_fixture_meets_floor(file: str, tonic: str, scale: str, floor: str):
    """The pipeline's scale guess should meet this fixture's accuracy floor."""
    path = LABELED_DIR / file
    if not path.is_file():
        pytest.skip(f"local labeled fixture missing: {file}")

    notes = extract_melody_notes(load_audio(path))
    result = match_scale(notes)
    assert result is not None, "expected a scale guess from a pitched melody"

    expected_label = f"{tonic} {scale.replace('_', ' ')}"
    candidates = [result.label] + [alt.label for alt in result.alternatives]

    if floor == "top1":
        assert result.label == expected_label, (
            f"top pick {result.label!r}, expected {expected_label!r}"
        )
    else:
        # "soft" and "known_miss" share the same bar: label somewhere in the list.
        assert expected_label in candidates, (
            f"{expected_label!r} not in {candidates!r}"
        )
