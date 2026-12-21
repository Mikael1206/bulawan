"""Classify hand landmarks into named gestures.

All coordinates are normalized (mirrored to screen orientation) and come from
:mod:`bulawan.vision`. Classification is pure geometry, so it is cheap and
runs well on CPU alongside MediaPipe.

Landmark indices (MediaPipe hand model, 21 points):
    0 wrist | 4 thumb tip | 8 index tip | 12 middle tip | 16 ring tip
    20 pinky tip | 5/9/13/17 MCPs | 6/10/14/18 PIPs
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .vision import Hand

W, TIP = 0, {  # shortcut maps
    "thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20,
}
MCP = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}
PIP = {"index": 6, "middle": 10, "ring": 14, "pinky": 18}


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass
class Gesture:
    """A classified hand pose plus the raw data actions need."""

    name: str                      # e.g. "pinch", "open_palm", or "none"
    landmarks: list
    hand_size: float               # wrist -> middle MCP distance (normalizer)
    pinch_dist: float              # thumb-tip <-> index-tip distance
    extended: dict[str, bool] = field(default_factory=dict)

    # -- convenient accessors used by pointer/scroll/volume modes -------------
    @property
    def index_tip(self):
        return self.landmarks[TIP["index"]]

    @property
    def palm_center(self):
        lm = self.landmarks
        xs = [lm[MCP[f]][0] for f in ("index", "middle", "ring", "pinky")]
        ys = [lm[MCP[f]][1] for f in ("index", "middle", "ring", "pinky")]
        return (sum(xs) / 4.0, sum(ys) / 4.0)

    @property
    def palm_y(self) -> float:
        return self.palm_center[1]

    def is_pinch_closed(self, threshold: float = 0.45) -> bool:
        return self.pinch_dist < threshold * self.hand_size


def classify(hand: Hand) -> Gesture:
    """Map a detected hand to a gesture name using landmark geometry."""
    lm = hand.landmarks
    wrist = lm[W]
    size = _dist(wrist, lm[MCP["middle"]]) or 1e-6

    ext = {
        finger: _dist(wrist, lm[TIP[finger]]) > _dist(wrist, lm[PIP[finger]]) * 1.12
        for finger in ("index", "middle", "ring", "pinky")
    }
    pinch_dist = _dist(lm[TIP["thumb"]], lm[TIP["index"]])
    g = Gesture(name="none", landmarks=lm, hand_size=size,
                pinch_dist=pinch_dist, extended=ext)

    n_ext = sum(ext.values())

    # --- pinch: thumb+index tips together, other fingers folded -------------
    if (g.is_pinch_closed()
            and not (ext["middle"] or ext["ring"] or ext["pinky"])):
        g.name = "pinch"
        return g

    # --- thumb-only: thumbs up / down ---------------------------------------
    if not n_ext and _is_thumb_out(lm, size):
        thumb_tip = lm[TIP["thumb"]]
        if thumb_tip[1] < wrist[1] - 0.35 * size:
            g.name = "thumb_up"
        elif thumb_tip[1] > wrist[1] + 0.35 * size:
            g.name = "thumb_down"
        return g

    # --- L shape: thumb + index, thumb pointing sideways ---------------------
    if ext["index"] and _is_thumb_out(lm, size) and not (ext["ring"] or ext["pinky"]):
        thumb_tip = lm[TIP["thumb"]]
        dx = thumb_tip[0] - wrist[0]
        dy = thumb_tip[1] - wrist[1]
        if abs(dx) > 0.6 * size and abs(dx) > abs(dy):
            g.name = "l_shape_left" if dx < 0 else "l_shape_right"
            return g

    # --- finger-count gestures ----------------------------------------------
    if ext["index"] and not any(
        ext[f] for f in ("middle", "ring", "pinky")
    ):
        g.name = "point"
    elif ext["index"] and ext["middle"] and not (ext["ring"] or ext["pinky"]):
        g.name = "victory"
    elif ext["index"] and ext["middle"] and ext["ring"] and not ext["pinky"]:
        g.name = "three"
    elif n_ext == 4 and _is_thumb_out(lm, size):
        g.name = "open_palm"
    elif n_ext == 4:
        g.name = "open_palm"
    elif n_ext == 0:
        g.name = "fist"
    return g


def _is_thumb_out(lm, size: float) -> bool:
    """True if the thumb is extended away from the palm (not tucked in)."""
    return _dist(lm[TIP["thumb"]], lm[MCP["middle"]]) > 0.75 * size
