# Roadmap (v1)

Ship one checkbox at a time. Check it off only after it works and is committed.

## Bootstrap

- [x] Cursor rules (incremental workflow + product scope)
- [x] Git repo initialized; local first commit
- [x] Push repo to GitHub
- [x] README with one-liner, v1 scope, and how to run (stub OK)

## Pipeline foundation

- [x] Project skeleton (app entry + folder layout)
- [x] Load `.wav` / `.mp3` → normalized mono/stereo buffer
- [x] Melody pitch extraction → timed note events (drum-free loops first)
- [x] Unit/fixture test with 1–2 known sample loops

## Key & scale

- [x] Key detection (tonic + major/minor) with confidence
- [x] Scale match against a small list (major, nat. minor, Dorian, Mixolydian, harmonic minor, pentatonics)
- [x] Show best match + alternatives (no fake certainty)

## Chords from melody

- [x] Segment melody by bar / half-bar (auto BPM + manual override)
- [x] Generate diatonic triads / simple 7ths that cover melody tones
- [x] Basic voice-leading / root motion smoothing
- [x] Export labeled chord list + `.mid` file

## Desktop UX (after core works)

- [x] Always-on-top sidecar window (`trackturn`, pywebview)
- [x] Drop audio in → real analysis in the window
- [x] Chord strip UI (labels + confidence)
- [x] Play / pause the uploaded loop in the window
- [x] One-click MIDI into FL workflow (Export reveals `.mid` in Explorer)

## Explicitly later (not v1)

- Drag MIDI out of TrackTurn into FL (native drag-from-window)
- Drum stem stripping
- Vocals
- Fancy voicings (Drop-2, open, etc.)
- Cloud / paid APIs
