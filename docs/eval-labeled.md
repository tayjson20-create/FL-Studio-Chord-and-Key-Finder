# Labeled fixture evaluation

Snapshot of accuracy checks before wiring the desktop drop UI.

The audio clips live in `fixtures/labeled/` and the harness in `scripts/`.
`tests/test_labeled_accuracy.py` enforces a minimum accuracy per clip on every
`pytest` run, so a scoring change cannot quietly make results worse.

To reproduce:

```powershell
python scripts/build_labeled_fixtures.py
python scripts/eval_labeled_fixtures.py
fl-chord-key fixtures\labeled\arcade_a_aeolian_lead.wav --bpm 152
```

## Fixture set

| File | Kind | Labeled key/scale | BPM | License |
|------|------|-------------------|-----|---------|
| `synth_c_major.wav` | synthetic sine | C major | 120 | CC0 (generated) |
| `synth_a_natural_minor.wav` | synthetic sine | A natural minor | 100 | CC0 (generated) |
| `synth_d_dorian.wav` | synthetic sine | D dorian | 110 | CC0 (generated) |
| `arcade_a_aeolian_lead.wav` | Colorosse lead stem | A Aeolian (= natural minor) | 152 | CC0-1.0 |
| `vellum_g_mixolydian_lead.wav` | Colorosse lead stem | G Mixolydian | 128 | CC0-1.0 |
| `rust_d_dorian_lead.wav` | Colorosse lead stem | D Dorian | 108 | CC-BY-4.0 (credit Colorosse) |

Labels for real stems come from the pack pages on [Colorosse](https://www.colorosse.com/assets/audio/music). Manifest: `fixtures/labeled/labels.json`.

## Results (2026-04-13 run)

| Metric | Score |
|--------|-------|
| Key tonic top-1 | 3/6 |
| Scale top-1 | 3/6 |
| Scale in winner **or** alternatives | 5/6 |
| Synthetic chord family hit | 9/12 |

### Per file

- **synth_c_major** — PASS. Scale + I–V–vi–IV chords exact.
- **synth_a_natural_minor** — PASS. Natural minor wins after emphasizing flat-6 (F).
- **synth_d_dorian** — PASS. Natural 6 (B) pulls Dorian ahead of C/G relatives.
- **arcade lead** — SOFT. Top pick E minor pentatonic (melody hangs on E); **A natural minor is in alternatives**.
- **vellum lead** — SOFT. Top pick D dorian (relative to G Mixolydian); **G mixolydian is in alternatives**.
- **rust lead** — MISS. Strong F major / F major pentatonic read; D dorian not in top alternatives on this stem alone.

## Takeaways

1. **Real files load and analyze** — WAV drop through the CLI path works on third-party stems.
2. **Clear synthetic melodies are solid** for key/scale and basic chord families.
3. **Real leads are mode-ambiguous** — relatives (Dorian ↔ Mixolydian ↔ major/minor) often swap the top pick; surfacing alternatives is doing real work.
4. **Not every labeled “lead” is a monophonic melody** — Rust’s lead reads like an F-centered arpeggio, so pack key ≠ what pitch tracking hears.

## Large tonic benchmark (Nottingham folk melodies)

Six clips cannot tell a real improvement from luck, so
`scripts/benchmark_nottingham.py` scores the scale matcher on 1,034 folk
melodies from the [cleaned Nottingham Music Database](https://github.com/jukedeck/nottingham-dataset)
(major/minor key signatures). It reads melody MIDI directly, so it tests
key/scale logic only. The dataset is GPL-3, so it downloads into the
gitignored `.cache/` on first run and is never committed.

Baseline (2026-12-14): **tonic 79.2%**, tonic + major/minor 78.6%.

### Tried and rejected: "home note" bonuses

Adding a score bonus to candidates whose tonic matches a cue note:

| Cue (bonus 0.10) | 6 labeled clips, top-1 | Nottingham tonic |
|------------------|------------------------|------------------|
| none | 3/6 | 79.2% |
| lowest note | 4/6 (fixes Vellum) | 70.7% |
| last note | 3/6, and drops a correct alternative | 85.6% |

- The lowest note is the tonic in only 23% of real melodies, so the Vellum fix was overfitting.
- The last note works for complete tunes, but a loop's last note is just where it wraps — on Arcade it points to E.
- Arcade and Rust are labeled from the full track (bass + chords); their melodies alone point elsewhere. That is a job for surfacing alternatives, not reweighting.

## Next improvements (not done yet)

- Prefer tonic candidates that appear in alternatives when confidence is low / gap is small.
- Optional user BPM + “confirm scale” picker in the UI (already planned).
- Try drum-free mix of lead+chords on hard stems, or let the user pick among alternatives.
