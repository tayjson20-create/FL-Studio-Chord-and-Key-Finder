"""TrackTurn desktop sidecar — a native always-on-top window around the HTML UI.

Uses pywebview to show `ui/trackturn-sidecar-mockup.html` in a real OS window
(no browser tab). JavaScript talks to Python through `window.pywebview.api`,
which is the `SidecarApi` object below:

    drop / click a file → analyze() runs the real pipeline → UI shows results
    Play                 → audio_data_url() feeds the loop to an HTML audio element
    Export MIDI          → export_midi() writes <name>_chords.mid beside the audio

Run with `trackturn` (after `pip install -e .[ui]`) or `python -m fl_chord_key.desktop`.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import threading
import time
from pathlib import Path

from fl_chord_key.analysis import (
    AnalysisError,
    AnalysisResult,
    analyze_file,
    export_result_midi,
)

# Repo layout: src/fl_chord_key/desktop.py → repo root is two levels above the package.
UI_FILE = Path(__file__).resolve().parents[2] / "ui" / "trackturn-sidecar-mockup.html"

# Panel is 460×640; the extra room shows a margin of the space background.
WINDOW_SIZE = (540, 780)

# Filter for the "choose a file" dialog (pywebview's "Description (*.ext;…)" format).
AUDIO_FILE_TYPES = ("Audio loops (*.wav;*.mp3;*.flac;*.ogg)",)

# Keep in-window playback light: data URLs for huge files freeze the UI.
_MAX_PLAYBACK_BYTES = 12 * 1024 * 1024


class SidecarApi:
    """Methods the HTML UI can call as `window.pywebview.api.<name>()`.

    Public methods are exposed to JavaScript and each call runs on its own
    thread. Anything starting with an underscore stays private to Python.
    """

    def __init__(self) -> None:
        self._window = None
        self._last_result: AnalysisResult | None = None
        # Calls can overlap (e.g. BPM re-run while exporting), so guard shared state.
        self._lock = threading.Lock()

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

    def choose_file(self) -> str | None:
        """Open the system file picker; return the chosen audio path or None."""
        if self._window is None:
            return None
        import webview

        picked = self._window.create_file_dialog(
            webview.FileDialog.OPEN, file_types=AUDIO_FILE_TYPES
        )
        return str(picked[0]) if picked else None

    def analyze(self, path: str, bpm=None, grid: str = "half_bar") -> dict:
        """Run the full pipeline on ``path`` and return display-ready results.

        Pass ``bpm=None`` (or omit it) to estimate tempo from the audio.
        Pass a number to force that tempo (BPM steppers / re-run).

        Returns ``{"ok": True, ...}`` on success or ``{"ok": False, "error": msg}``
        with a short message the window can show directly.
        """
        # JS null becomes Python None; an empty string also means "auto".
        bpm_arg: float | None
        if bpm is None or bpm == "":
            bpm_arg = None
        else:
            bpm_arg = float(bpm)
        try:
            result = analyze_file(path, bpm=bpm_arg, grid=str(grid))
        except AnalysisError as exc:
            return {"ok": False, "error": str(exc)}
        except Exception:  # noqa: BLE001 — never leave the UI spinning on a crash
            return {"ok": False, "error": "Could not analyze this file"}
        with self._lock:
            self._last_result = result
        return result.to_dict()

    def export_midi(self) -> dict:
        """Write the last analysis' chords to a .mid file next to the audio."""
        with self._lock:
            result = self._last_result
        if result is None:
            return {"ok": False, "error": "Analyze a loop first"}
        try:
            out_path = export_result_midi(result)
        except (AnalysisError, OSError) as exc:
            return {"ok": False, "error": str(exc) or "Could not write MIDI"}
        return {"ok": True, "path": str(out_path)}

    def audio_data_url(self) -> dict:
        """Return the last analyzed loop as a browser-playable data URL.

        The page cannot freely open arbitrary ``file://`` paths, so Python
        reads the bytes and hands back ``data:audio/...;base64,...`` for an
        HTML ``<audio>`` element. Large files are refused so the UI stays snappy.
        """
        with self._lock:
            result = self._last_result
        if result is None:
            return {"ok": False, "error": "Analyze a loop first"}
        path = result.path
        try:
            size = path.stat().st_size
        except OSError as exc:
            return {"ok": False, "error": str(exc) or "Could not read audio"}
        if size > _MAX_PLAYBACK_BYTES:
            return {"ok": False, "error": "File too large to play in-window"}
        mime, _ = mimetypes.guess_type(path.name)
        if not mime or not mime.startswith("audio/"):
            # mimetypes sometimes misses .wav on Windows; fall back by suffix.
            mime = {
                ".wav": "audio/wav",
                ".mp3": "audio/mpeg",
                ".flac": "audio/flac",
                ".ogg": "audio/ogg",
            }.get(path.suffix.lower(), "audio/wav")
        try:
            raw = path.read_bytes()
        except OSError as exc:
            return {"ok": False, "error": str(exc) or "Could not read audio"}
        encoded = base64.b64encode(raw).decode("ascii")
        return {"ok": True, "dataUrl": f"data:{mime};base64,{encoded}"}

    def _on_drop(self, event: dict) -> None:
        """Hand a dropped file's full path to the page, which then calls analyze().

        Only Python sees the real path (pywebview adds `pywebviewFullPath`);
        the browser side only knows the bare file name.
        """
        files = event.get("dataTransfer", {}).get("files", [])
        if not files or self._window is None:
            return
        full_path = files[0].get("pywebviewFullPath")
        if full_path:
            # json.dumps makes a safe JavaScript string literal (quotes, backslashes).
            self._window.evaluate_js(f"window.trackturn.analyzePath({json.dumps(full_path)})")


def main() -> int:
    """Open the TrackTurn window and block until it is closed."""
    try:
        import webview
        from webview.dom import DOMEventHandler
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

    def bind_drop() -> None:
        # Subscribe after the page loads, when the DOM can be reached from Python.
        window.dom.document.events.drop += DOMEventHandler(api._on_drop, prevent_default=True)

    window.events.loaded += bind_drop
    webview.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
