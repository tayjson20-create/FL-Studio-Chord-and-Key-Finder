# FL Melody → Chords

Local desktop sidecar that takes an **instrumental melody/loop**, detects **key + scale**, and generates a **fitting chord progression** as labeled chords and MIDI for FL Studio.

> Status: early bootstrap. Pipeline and UI are not implemented yet — see [`docs/roadmap.md`](docs/roadmap.md).

## v1 goal

1. Drop in a drum-free (preferred) instrumental `.wav` / `.mp3`
2. Get key + scale with confidence (and alternatives)
3. Get diatonic chords that support the melody
4. Export `.mid` you can use in FL Studio

## Not in v1

- Vocals
- Cloud APIs
- Fancy voicing packs / full Scaler-style suite
- Perfect analysis of dense full mixes

## Pipeline (planned)

```text
audio → melody notes → key/scale → chords → MIDI export
```

## Run

Coming soon (project skeleton not set up yet).

## Development

Work happens in **small commits** — one focused step at a time. Roadmap: [`docs/roadmap.md`](docs/roadmap.md).
