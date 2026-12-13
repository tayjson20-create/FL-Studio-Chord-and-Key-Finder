"""Tests for the desktop sidecar bridge (no real window is opened).

A fake window stands in for pywebview's Window so we can prove the
JavaScript-callable methods change the right window properties.
"""

from __future__ import annotations

import time

from fl_chord_key.desktop import UI_FILE, SidecarApi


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
