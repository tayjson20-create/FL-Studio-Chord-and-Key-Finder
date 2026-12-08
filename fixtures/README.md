# Fixtures

Small audio files used by tests and for quick CLI checks.

| File | What it is |
|------|------------|
| `sine_a4.wav` | 0.25 s mono sine at 440 Hz (A4), 22050 Hz sample rate |
| `sine_a4.mp3` | Same tone encoded as MP3 (built by tests / bundled ffmpeg) |

These are **not** musical loops — just enough signal to prove WAV + MP3 loading works.
Real drum-free melody loops can be added later for pitch/key tests.

If `sine_a4.mp3` is missing, `pytest` recreates it from the WAV automatically.
