# FL Studio Chord & Key Finder

A lightweight, local desktop sidecar for FL Studio producers.

**v1 goal:** given an instrumental melody or melodic loop, detect the **key and specific scale**, then generate a **fitting chord progression** you can drop into your project as MIDI.

> Status: early bootstrap. Product scope and roadmap are defined; the analysis pipeline and UI are not built yet. See [`docs/roadmap.md`](docs/roadmap.md).

---

## The problem

When you have a melody or instrumental loop and want chords under it, the usual tools fight you:

- Generic audio-to-MIDI fills the Piano Roll with ghost notes from overtones, reverb, and (if present) drums.
- Key/scale guessing is often a blunt “major vs minor” guess with no confidence.
- Chord tools either lock you into a paid plugin workflow or treat the track like raw frequencies instead of a melody that implies harmony.

This project aims at one job only: **melody in → key/scale + usable chords out**, locally, in a form that fits an FL Studio workflow.

---

## What version 1 hopes to achieve

v1 is a focused portfolio/side project, not a commercial Scaler competitor. Success means a producer can do this loop reliably:

1. **Drop in** an instrumental `.wav` or `.mp3` (preferably a drum-free melodic loop).
2. **See the key and scale** — e.g. `D Dorian` — with a confidence score and sensible alternatives when the answer is ambiguous.
3. **See a chord strip** that supports that melody (labels like `Fm7 → DbMaj7 → AbMaj7 → Eb`).
4. **Export MIDI** for those chords and bring it into FL Studio’s Channel Rack / Piano Roll.

### Inputs (v1)

| Preferred | Acceptable later / harder |
|-----------|---------------------------|
| Drum-free melodic instrumentals | Loops that also contain drums |
| Clear pitched melody / lead / keys | Dense full-mix beats |
| Short loops / phrases | Full-song analysis |

**Out of scope for v1:** vocals, cloud processing, paid APIs.

### Outputs (v1)

- **Key + scale label** with confidence (and alternatives when useful)
- **Chord progression** as readable labels
- **MIDI file** (`.mid`) with voiced chords ready to audition in FL Studio

Optional polish once the core works: always-on-top sidecar UI, drag-and-drop MIDI into FL. Those are on the roadmap after the analysis path is solid.

---

## How it should reason (pipeline)

v1 is **melody-led**, not “blind full-mix transcription.”

```text
audio file
    → load / normalize
    → extract melody note events (pitch + timing)
    → detect key + score candidate scales
    → segment by bar / half-bar
    → choose diatonic chords that cover melody tones
    → smooth basic voice leading
    → export labels + MIDI
```

### Key & scale

- Detect tonic and major/minor first.
- Score against a small, explicit scale set, for example:
  - major
  - natural minor
  - Dorian
  - Mixolydian
  - harmonic minor
  - common pentatonics
- Prefer honest output over fake certainty:
  - best match + confidence
  - short list of alternatives when scores are close

### Chords from melody

- Window the melody (bar / half-bar; tempo detected or user-set).
- Prefer **diatonic triads and simple 7ths** whose chord tones explain the melody notes in that window.
- Apply light smoothing so roots/voicings don’t leap wildly without musical reason.
- Keep the rules explainable — this should look like music-theory post-processing, not a black box.

---

## What v1 is deliberately not

To keep the project shippable and the GitHub history readable:

- Not a full DAW or VST host
- Not a vocal pitch / lyric tool
- Not a cloud AI credit product
- Not a promise of perfect chords on messy full mixes
- Not fancy voicing packs (Drop-2, open voicings, etc.) until basic detection works
- Not drum stem separation on day one (may come later if drum-free input isn’t enough)

---

## Intended FL Studio experience (target)

Once the desktop shell exists:

1. Float the app beside FL Studio (always-on-top utility).
2. Drag a bounce or sample onto the window.
3. Read key/scale + chord cards.
4. Export or drag MIDI onto a synth / into the Piano Roll.

Until that UI exists, the milestone that matters is: **correct-enough analysis + MIDI export** on known fixture loops.

---

## Development approach

This repo is built in **small steps** with frequent commits — one focused change at a time — so the history shows intentional progress instead of a single giant dump.

Detailed checklist: [`docs/roadmap.md`](docs/roadmap.md).

### Current bootstrap status

- [x] Project rules and scope
- [x] GitHub remote
- [x] README / roadmap
- [x] App skeleton
- [x] Audio load (normalized mono buffer)
- [x] Melody pitch extraction (timed note events via librosa pYIN; optional Basic Pitch backend)
- [x] Key detection (tonic + major/minor with confidence)
- [x] Specific scale matching + alternatives
- [x] Melody segmentation (bar / half-bar, `--bpm` / `--grid`)
- [x] Diatonic chord generation from melody segments
- [x] Basic voice-leading (closed voicings, small motion)
- [x] MIDI export (`--midi`)
- [x] Desktop sidecar window (always-on-top, `trackturn`)
- [x] Real drop → analysis in the window (+ MIDI export)
- [x] Export MIDI reveals the file in Explorer (drag into FL)

---

## Run

Requires Python 3.11+.

**Important (Windows):** `fl-chord-key` only works after the project virtualenv is activated (or you call it through `.venv`). A plain PowerShell window will say the command is not recognized.

### One-time setup

```powershell
cd "C:\Users\tayjs\OneDrive - College of Charleston\Desktop\FlWeekendProject"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

If activation is blocked, run once:  
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### Every new terminal

```powershell
cd "C:\Users\tayjs\OneDrive - College of Charleston\Desktop\FlWeekendProject"
.\.venv\Scripts\Activate.ps1
fl-chord-key
fl-chord-key --version
fl-chord-key .\fixtures\sine_a4.wav
fl-chord-key .\fixtures\sine_a4.mp3
fl-chord-key --midi .\fixtures\sine_a4.wav
fl-chord-key --midi-out .\exports\loop_chords.mid .\fixtures\sine_a4.wav
pytest
```

### Without activating the venv

```powershell
.\.venv\Scripts\fl-chord-key.exe .\fixtures\sine_a4.mp3
.\.venv\Scripts\python.exe -m fl_chord_key .\fixtures\sine_a4.mp3
```

`.wav` / `.flac` / `.ogg` load via `soundfile`. `.mp3` loads via a **bundled ffmpeg** (`imageio-ffmpeg`) — no separate ffmpeg install needed.

Passing a file runs the full analysis path (notes → key/scale → segments → chords). Add `--midi` to write `<name>_chords.mid` next to the audio, or `--midi-out path\to\out.mid` for an explicit path.

You do **not** need to bring your own loop yet — fixtures include a short A4 sine as WAV (and MP3 is created automatically by tests if missing).

### TrackTurn desktop window

The sidecar opens as its own always-on-top window (no browser tab):

```powershell
pip install -e ".[ui]"
trackturn
# or: python -m fl_chord_key.desktop
```

Drop a `.wav` / `.mp3` on the window (or click it to pick a file) to run the real analysis. TrackTurn estimates BPM from the loop on the first pass (you can still change it with the steppers). Use the play button on the results bar to hear the loop back. Changing BPM or grid re-runs analysis, and **Export MIDI** writes `<name>_chords.mid` next to the sample and opens Explorer with that file selected so you can drag it into FL. The pin button toggles always-on-top; the × closes the app.

Opening `ui/trackturn-sidecar-mockup.html` in a plain browser still works as a design preview with demo data.

---

## Credits

Default melody extraction uses [librosa](https://librosa.org/)’s **pYIN**.

An optional multipitch backend wraps [**Basic Pitch**](https://github.com/spotify/basic-pitch) (Spotify Audio Intelligence Lab), licensed under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). It is not a required dependency; enable it in code with `extract_melody_notes(..., backend="basic_pitch")` after installing Basic Pitch yourself. If you use that backend in research, cite their ICASSP 2022 paper: [A Lightweight Instrument-Agnostic Model for Polyphonic Note Transcription and Multipitch Estimation](https://arxiv.org/abs/2203.09893).

Real-world test loops in `fixtures/labeled/` are lead stems by [Colorosse](https://www.colorosse.com/assets/audio/music) (Oğuzhan Girgin): Arcade and Vellum under CC0-1.0, and [Rust](https://www.colorosse.com/assets/audio/music/rust-music-loop) under [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). Full per-file details are in [`fixtures/labeled/README.md`](fixtures/labeled/README.md).

---

## License

TBD.
