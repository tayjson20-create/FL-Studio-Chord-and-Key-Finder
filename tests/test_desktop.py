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
