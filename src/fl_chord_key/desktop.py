"""TrackTurn desktop sidecar — a native always-on-top window around the HTML UI.

Uses pywebview to show `ui/trackturn-sidecar-mockup.html` in a real OS window
(no browser tab). JavaScript talks to Python through `window.pywebview.api`,
which is the `SidecarApi` object below.

Run with `trackturn` (after `pip install -e .[ui]`) or `python -m fl_chord_key.desktop`.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

# Repo layout: src/fl_chord_key/desktop.py → repo root is two levels above the package.
UI_FILE = Path(__file__).resolve().parents[2] / "ui" / "trackturn-sidecar-mockup.html"

# Panel is 460×640; the extra room shows a margin of the space background.
WINDOW_SIZE = (540, 780)


class SidecarApi:
    """Methods the HTML UI can call as `window.pywebview.api.<name>()`.

    The window is stored on a leading-underscore attribute so pywebview does
    not try to expose the window object itself to JavaScript.
    """

    def __init__(self) -> None:
        self._window = None

    def attach(self, window) -> None:
        """Remember the window so the API methods can control it."""
        self._window = window

    def _later(self, action, delay_s: float = 0.0) -> None:
        """Run a window change off the JS-bridge call.

        Changing the window while JavaScript is still waiting on this call can
        deadlock the Windows UI thread, so we return first and act right after.
        """

        def run() -> None:
            if delay_s:
                time.sleep(delay_s)
            action()

        threading.Thread(target=run, daemon=True).start()

    def set_on_top(self, enabled: bool) -> bool:
        """Pin or unpin the window above other apps (like FL Studio).

        Returns the requested on-top state so the UI can sync its pin button.
        """
        enabled = bool(enabled)
        window = self._window
        if window is not None:
            self._later(lambda: setattr(window, "on_top", enabled))
        return enabled

    def close(self) -> None:
        """Close the sidecar window (ends the app)."""
        window = self._window
        if window is not None:
            # Short pause so the page receives this call's reply before it is torn down.
            self._later(window.destroy, delay_s=0.15)


def main() -> int:
    """Open the TrackTurn window and block until it is closed."""
    try:
        import webview
    except ImportError:
        print("pywebview is not installed. Run: pip install -e .[ui]")
        return 1

    if not UI_FILE.is_file():
        print(f"UI file not found: {UI_FILE}")
        return 1

    api = SidecarApi()
    window = webview.create_window(
        "TrackTurn",
        url=str(UI_FILE),
        js_api=api,
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=WINDOW_SIZE,
        on_top=True,
        background_color="#03050C",
    )
    api.attach(window)
    webview.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
