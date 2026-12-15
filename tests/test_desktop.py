"""Tests for the desktop sidecar bridge (no real window is opened).

A fake window stands in for pywebview's Window so we can prove the
JavaScript-callable methods change the right window properties.
"""

from __future__ import annotations

import time
from unittest.mock import patch

from fl_chord_key.chords import ChordEvent
from fl_chord_key.desktop import UI_FILE, SidecarApi, reveal_in_explorer


class _FakeWindow:
    """Records on-top changes and destroy calls like a pywebview Window."""

    def __init__(self) -> None:
        self.on_top = True
        self.destroyed = False

    def destroy(self) -> None:
        self.destroyed = True


def _wait_for(check, timeout_s: float = 1.0) -> bool:
    """Poll until ``check()`` is true; bridge actions run on a helper thread."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return False


def test_ui_file_exists() -> None:
    """The window loads a real HTML file from the repo's ui/ folder."""
    assert UI_FILE.is_file()


def test_set_on_top_toggles_window() -> None:
    """Unpinning from the UI turns off always-on-top on the window."""
    window = _FakeWindow()
    api = SidecarApi()
    api.attach(window)

    assert api.set_on_top(False) is False
    assert _wait_for(lambda: window.on_top is False)


def test_close_destroys_window() -> None:
    """The close button ends the app by destroying the window."""
    window = _FakeWindow()
    api = SidecarApi()
    api.attach(window)

    api.close()
    assert _wait_for(lambda: window.destroyed)


def test_analyze_bad_file_returns_error_dict(tmp_path) -> None:
    """Failures come back as {ok: False, error} so the UI never hangs."""
    bad = tmp_path / "notes.txt"
    bad.write_text("not audio")
    data = SidecarApi().analyze(str(bad))
    assert data["ok"] is False
    assert data["error"]


def test_export_before_analyze_is_refused() -> None:
    """Export MIDI needs an analysis first."""
    data = SidecarApi().export_midi()
    assert data == {"ok": False, "error": "Analyze a loop first"}


def _result_with_one_chord(wav_path):
    """Minimal AnalysisResult that export_result_midi can write."""
    from fl_chord_key.analysis import AnalysisResult

    return AnalysisResult(
        path=wav_path,
        bpm=120.0,
        bpm_detected=True,
        grid="half_bar",
        duration_s=1.0,
        note_count=1,
        key_label="C major",
        tonic="C",
        scale="major",
        scale_confidence=0.9,
        user_picked=False,
        alternatives=[],
        progression=[
            ChordEvent(
                label="C",
                pitch_classes=(0, 4, 7),
                start_s=0.0,
                end_s=1.0,
                segment_index=0,
                voiced_midi=(60, 64, 67),
            )
        ],
    )


def test_export_midi_reveals_written_file(tmp_path) -> None:
    """After a successful write, Export asks the OS to select the .mid file."""
    wav = tmp_path / "loop.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 12)
    api = SidecarApi()
    api._last_result = _result_with_one_chord(wav)

    with patch("fl_chord_key.desktop.reveal_in_explorer", return_value=True) as reveal:
        data = api.export_midi()

    assert data["ok"] is True
    assert data["revealed"] is True
    written = (tmp_path / "loop_chords.mid").resolve()
    assert written.is_file()
    assert data["path"] == str(written)
    reveal.assert_called_once_with(written)


def test_export_midi_still_ok_when_reveal_fails(tmp_path) -> None:
    """Explorer failing must not turn a good export into an error for the UI."""
    wav = tmp_path / "loop.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 12)
    api = SidecarApi()
    api._last_result = _result_with_one_chord(wav)

    with patch(
        "fl_chord_key.desktop.reveal_in_explorer",
        side_effect=RuntimeError("no desktop"),
    ):
        data = api.export_midi()

    assert data["ok"] is True
    assert data["revealed"] is False
    assert (tmp_path / "loop_chords.mid").is_file()


def test_reveal_in_explorer_missing_file_is_false(tmp_path) -> None:
    """Do not launch Explorer for a path that was never written."""
    missing = tmp_path / "nope.mid"
    assert reveal_in_explorer(missing) is False


def test_audio_data_url_before_analyze_is_refused() -> None:
    """Play needs an analysis first so Python knows which file to read."""
    data = SidecarApi().audio_data_url()
    assert data == {"ok": False, "error": "Analyze a loop first"}


def test_audio_data_url_returns_playable_payload(tmp_path) -> None:
    """After analysis, Play gets a data:audio URL built from the real file."""
    from fl_chord_key.analysis import AnalysisResult

    wav = tmp_path / "loop.wav"
    # Minimal RIFF header bytes are enough for the bridge; we do not decode here.
    wav.write_bytes(b"RIFF" + b"\x00" * 12)
    api = SidecarApi()
    api._last_result = AnalysisResult(
        path=wav,
        bpm=120.0,
        bpm_detected=True,
        grid="half_bar",
        duration_s=0.1,
        note_count=0,
        key_label="C major",
        tonic="C",
        scale="major",
        scale_confidence=0.5,
        user_picked=False,
        alternatives=[],
        progression=[],
    )
    data = api.audio_data_url()
    assert data["ok"] is True
    assert data["dataUrl"].startswith("data:audio/wav;base64,")


def test_drop_passes_full_path_to_page() -> None:
    """A drop event forwards the real path to the page as a safe JS string."""

    class _JsWindow(_FakeWindow):
        def __init__(self) -> None:
            super().__init__()
            self.scripts: list[str] = []

        def evaluate_js(self, code: str) -> None:
            self.scripts.append(code)

    window = _JsWindow()
    api = SidecarApi()
    api.attach(window)
    api._on_drop(
        {"dataTransfer": {"files": [{"pywebviewFullPath": r"C:\loops\my loop.wav"}]}}
    )
    assert window.scripts == ['window.trackturn.analyzePath("C:\\\\loops\\\\my loop.wav")']
