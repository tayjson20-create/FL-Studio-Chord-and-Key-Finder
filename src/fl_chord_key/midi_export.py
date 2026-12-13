"""MIDI export — pipeline stage 5 (write voiced chords to a .mid file).

Takes ChordEvents that already have ``voiced_midi`` numbers and writes a
simple Type-1 MIDI file you can drag into FL Studio's Channel Rack /
Piano Roll.

Timing uses the chord window start/end times and the same BPM the
segmentation step used, so bars line up with what the CLI printed.
"""

from __future__ import annotations

from pathlib import Path

import mido

from fl_chord_key.chords import ChordEvent

# Standard MIDI ticks per quarter note (beat). Higher = finer timing.
_TICKS_PER_BEAT = 480
_NOTE_VELOCITY = 80


def export_chords_midi(
    progression: list[ChordEvent],
    path: str | Path,
    *,
    bpm: float = 120.0,
) -> Path:
    """Write voiced chords to a ``.mid`` file.

    Args:
        progression: Chords with ``voiced_midi`` filled (run voice-leading first).
        path: Output file path (parent folders are created if needed).
        bpm: Tempo stored in the MIDI file and used to convert seconds → ticks.

    Returns:
        Resolved path to the written file.

    Raises:
        ValueError: If any chord is missing voicing, or bpm is not positive.
    """
    if bpm <= 0:
        raise ValueError(f"bpm must be positive, got {bpm}")

    for chord in progression:
        if not chord.voiced_midi:
            raise ValueError(
                f"Chord '{chord.label}' has no voiced_midi — "
                "run smooth_voice_leading before export."
            )

    out = Path(path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    mid = mido.MidiFile(ticks_per_beat=_TICKS_PER_BEAT)
    track = mido.MidiTrack()
    mid.tracks.append(track)

    # Tempo meta-message: MIDI wants microseconds per quarter note.
    tempo = mido.bpm2tempo(bpm)
    track.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    track.append(mido.MetaMessage("track_name", name="Chords", time=0))

    # Absolute tick timeline → convert to delta times mido expects.
    events: list[tuple[int, mido.Message]] = []
    for chord in progression:
        start_tick = _seconds_to_ticks(chord.start_s, bpm=bpm)
        end_tick = _seconds_to_ticks(chord.end_s, bpm=bpm)
        if end_tick <= start_tick:
            end_tick = start_tick + _TICKS_PER_BEAT // 4  # tiny fallback
        for note in chord.voiced_midi:
            events.append(
                (
                    start_tick,
                    mido.Message(
                        "note_on", note=int(note), velocity=_NOTE_VELOCITY, time=0
                    ),
                )
            )
            events.append(
                (
                    end_tick,
                    mido.Message("note_off", note=int(note), velocity=0, time=0),
                )
            )

    # Sort by time; note_offs before note_ons at the same tick keeps gaps clean.
    events.sort(key=lambda item: (item[0], 0 if item[1].type == "note_off" else 1))

    last_tick = 0
    for abs_tick, message in events:
        message.time = max(0, abs_tick - last_tick)
        track.append(message)
        last_tick = abs_tick

    track.append(mido.MetaMessage("end_of_track", time=0))
    mid.save(str(out))
    return out


def _seconds_to_ticks(seconds: float, *, bpm: float) -> int:
    """Convert a time in seconds to MIDI ticks at the given tempo."""
    beats = seconds * (bpm / 60.0)
    return int(round(beats * _TICKS_PER_BEAT))
