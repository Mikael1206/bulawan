"""Volume and media control.

Volume uses ``pactl`` (PulseAudio/PipeWire). Media playback talks to any
running MPRIS player (mpv, VLC, Rhythmbox, Spotify, browsers...) over D-Bus
using ``gdbus`` — no extra packages required.
"""

from __future__ import annotations

import logging
import re
import subprocess

log = logging.getLogger(__name__)


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def get_volume() -> int:
    """Current default sink volume as a percentage (0-100+)."""
    out = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"]).stdout
    match = re.search(r"/\s*(\d+)%", out)
    return int(match.group(1)) if match else 0


def set_volume(pct: int) -> int:
    """Set the default sink volume; returns the new value clamped to 0-150."""
    pct = max(0, min(150, int(pct)))
    _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"])
    return pct


def toggle_mute() -> None:
    _run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"])


def _mpris(method: str) -> None:
    """Invoke an MPRIS Player method on the first (preferred) media player."""
    listing = _run(["gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
                    "--object-path", "/org/freedesktop/DBus",
                    "--method", "org.freedesktop.DBus.ListNames"]).stdout
    names = re.findall(r'"(org\.mpris\.MediaPlayer2\.[^"]+)"', listing)
    if not names:
        log.info("No MPRIS media player running; media command ignored.")
        return
    # Prefer standalone players over browser tabs if several are present.
    priority = [n for n in names if "firefox" not in n and "chrom" not in n]
    dest = (priority or names)[0]
    _run(["gdbus", "call", "--session", "--dest", dest,
          "--object-path", "/org/mpris/MediaPlayer2",
          "--method", f"org.mpris.MediaPlayer2.Player.{method}"])


def media_play_pause() -> None:
    _mpris("PlayPause")


def media_next() -> None:
    _mpris("Next")


def media_previous() -> None:
    _mpris("Previous")
