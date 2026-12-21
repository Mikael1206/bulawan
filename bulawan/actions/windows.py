"""Window management via wmctrl (switch, snap, close, minimize, workspaces)."""

from __future__ import annotations

import logging
import subprocess

log = logging.getLogger(__name__)


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def screen_geometry() -> tuple[int, int]:
    """(width, height) of the desktop, from `wmctrl -d` (handles multi-head = whole desktop)."""
    out = _run(["wmctrl", "-d"]).stdout
    for line in out.splitlines():
        if line.split()[1] == "*":  # current desktop
            geom = line.split()[3]  # e.g. "1920x1080"
            w, h = geom.split("x")
            return int(w), int(h)
    return 1920, 1080


def active_window() -> str | None:
    """Window id of the currently focused window (via Xlib through pynput)."""
    try:
        from Xlib import display  # provided transitively by pynput on X11
    except ImportError:
        return None
    d = display.Display()
    root = d.screen().root
    prop = root.get_full_property(
        d.intern_atom("_NET_ACTIVE_WINDOW"), 0
    )
    if not prop or not prop.value:
        return None
    return str(prop.value[0])


def _window_ids() -> list[str]:
    out = _run(["wmctrl", "-l"]).stdout
    return [line.split()[0] for line in out.splitlines() if line.strip()]


def window_next() -> None:
    """Focus the next window in the stacking order (Alt-Tab via gestures)."""
    current = active_window()
    ids = _window_ids()
    if len(ids) < 2:
        return
    if current in ids:
        nxt = ids[(ids.index(current) + 1) % len(ids)]
    else:
        nxt = ids[0]
    _run(["wmctrl", "-i", "-a", nxt])


def _snap(x: int, w: int) -> None:
    _, h = screen_geometry()
    _run(["wmctrl", "-r", ":ACTIVE:", "-e", f"0,{x},0,{w},{h}"])


def window_snap_left() -> None:
    w, _ = screen_geometry()
    _snap(0, w // 2)


def window_snap_right() -> None:
    w, _ = screen_geometry()
    _snap(w // 2, w // 2)


def window_close() -> None:
    _run(["wmctrl", "-c", ":ACTIVE:"])


def window_minimize() -> None:
    _run(["wmctrl", "-r", ":ACTIVE:", "-b", "add,hidden"])


def workspace_next() -> None:
    _run(["wmctrl", "-s", "next"])


def workspace_prev() -> None:
    _run(["wmctrl", "-s", "prev"])
