"""Load and validate the Bulawan gesture configuration (config.yaml)."""

from __future__ import annotations

import os
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO_ROOT / "config.yaml"

# Sensible defaults; everything here can be overridden from config.yaml.
DEFAULTS = {
    "camera_index": 0,
    "num_hands": 1,
    "hold_ms": 300,        # a gesture must be held this long before it fires
    "cooldown_ms": 600,    # minimum gap between two fired actions
    "pointer": {"enabled": True, "min_cutoff": 1.0, "beta": 0.007},
    "scroll": {"speed": 40},
    "volume": {"step_pct": 100},  # full vertical hand travel changes volume by this much
    "apps": {},
    "gestures": {
        "pinch":        {"action": "mouse_click"},
        "point":        {"mode": "pointer"},
        "fist":         {"mode": "scroll"},
        "open_palm":    {"mode": "volume"},
        "victory":      {"action": "window_next"},
        "thumb_up":     {"action": "media_play_pause"},
        "thumb_down":   {"action": "media_next"},
        "l_shape_left": {"action": "window_snap_left"},
        "l_shape_right": {"action": "window_snap_right"},
        "three":        {"action": "screenshot"},
    },
}


def load_config(path: str | os.PathLike | None = None) -> dict:
    """Load config.yaml, merge it over the defaults, and return the config dict."""
    config_path = Path(path) if path else DEFAULT_CONFIG
    user_cfg: dict = {}
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as fh:
            user_cfg = yaml.safe_load(fh) or {}

    cfg = _deep_merge(DEFAULTS, user_cfg)

    # Gesture entries are flat one-key mappings: replace them wholesale
    # instead of deep-merging, so an override can't inherit stale keys
    # (e.g. a leftover "mode" from the defaults).
    if "gestures" in user_cfg:
        cfg["gestures"] = {**DEFAULTS["gestures"], **user_cfg["gestures"]}
    return cfg


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out
