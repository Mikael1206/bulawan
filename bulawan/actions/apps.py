"""App launching and screenshots."""

from __future__ import annotations

import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

TOOLS = {  # screenshot tool candidates -> arg template
    "gnome-screenshot": ["gnome-screenshot", "-f"],
    "scrot": ["scrot", "-o"],
    "flameshot": ["flameshot", "full", "-p"],
}


def _pick_tool() -> str | None:
    for tool in TOOLS:
        if shutil.which(tool):
            return tool
    return None


def screenshot(out_dir: str | None = None) -> Path | None:
    """Take a screenshot into ~/Pictures (or out_dir); returns the file path."""
    tool = _pick_tool()
    if not tool:
        log.warning("No screenshot tool found (gnome-screenshot/scrot/flameshot).")
        return None
    target_dir = Path(out_dir) if out_dir else Path.home() / "Pictures"
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"bulawan-{datetime.now():%Y%m%d-%H%M%S}.png"
    try:
        subprocess.run(TOOLS[tool] + [str(path)], check=False, timeout=15)
    except subprocess.TimeoutExpired:
        log.warning("Screenshot timed out.")
        return None
    log.info("Screenshot saved: %s", path)
    return path


def launch(command: str) -> None:
    """Launch a user-configured application command in the background."""
    subprocess.Popen(command, shell=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
