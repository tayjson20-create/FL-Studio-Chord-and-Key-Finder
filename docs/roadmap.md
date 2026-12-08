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

- [ ] Key detection (tonic + major/minor) with confidence
- [ ] Scale match against a small list (major, nat. minor, Dorian, Mixolydian, harmonic minor, pentatonics)
- [ ] Show best match + alternatives (no fake certainty)

## Chords from melody

- [ ] Segment melody by bar / half-bar (tempo: detect or user-set)
- [ ] Generate diatonic triads / simple 7ths that cover melody tones
- [ ] Basic voice-leading / root motion smoothing
- [ ] Export labeled chord list + `.mid` file

## Desktop UX (after core works)

- [ ] Always-on-top sidecar window (drop audio in)
- [ ] Chord strip UI (labels + confidence)
- [ ] Drag / drop or one-click MIDI into FL workflow

## Explicitly later (not v1)

- Drum stem stripping
- Vocals
- Fancy voicings (Drop-2, open, etc.)
- Cloud / paid APIs
