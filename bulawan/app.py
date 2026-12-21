"""Main Bulawan loop: vision -> gesture -> state machine -> system actions.

Design rules that keep gestures from misfiring:
  * a gesture must be held ``hold_ms`` continuously before it triggers,
  * discrete actions have a ``cooldown_ms`` gap after firing,
  * continuous modes (pointer/scroll/volume) start only after the hold and
    end after the pose has been absent for a grace period.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from . import actions
from .actions import apps, audio, pointer, windows
from .config import load_config
from .gestures import Gesture, classify
from .overlay import draw_hud, notify
from .smoothing import OneEuroFilter
from .vision import HandTracker

log = logging.getLogger(__name__)

GAP_TOLERANCE = 0.20      # seconds a pose may disappear without resetting holds
MODE_GRACE = 0.35         # seconds of wrong pose before a mode exits

# Poses that don't kick you out of a mode (e.g. pinching inside pointer mode).
MODE_POSES = {
    "pointer": {"point", "pinch"},
    "scroll": {"fist"},
    "volume": {"open_palm"},
}


class Bulawan:
    def __init__(self, cfg: dict, show: bool = False) -> None:
        self.cfg = cfg
        self.show = show
        self.mode: Optional[str] = None       # "pointer" | "scroll" | "volume"
        self._mode_data: dict = {}
        self._mode_last_match: float = 0.0

        self._current: Optional[str] = None   # gesture name being held
        self._hold_start: Optional[float] = None
        self._last_real: Optional[float] = None  # last frame with a real pose
        self._fired: bool = False
        self._cooldown_until: float = 0.0

        self._filters = {"x": OneEuroFilter(), "y": OneEuroFilter()}
        self._last_notify: float = 0.0

    # ------------------------------------------------------------------ run
    def run(self) -> None:
        with HandTracker(self.cfg["camera_index"], self.cfg["num_hands"]) as tracker:
            log.info("Bulawan running. Ctrl+C to stop.")
            for t, frame, hands in tracker.frames():
                gesture = classify(hands[0]) if hands else None
                if self.show:
                    frame = draw_hud(frame, gesture, self)
                self.update(gesture, t)
                if self.show and cv2_should_quit():
                    break

    def update(self, gesture: Optional[Gesture], t: float) -> None:
        if self.mode:
            self._in_mode(gesture, t)
            return
        self._hold_detect(gesture, t)

    def notify(self, title: str, body: str) -> None:
        """Rate-limited desktop notification so rapid mode changes don't spam."""
        now = time.monotonic()
        if now - self._last_notify < 1.5:
            return
        self._last_notify = now
        notify(title, body)

    # ------------------------------------------------------ hold detection
    def _hold_detect(self, gesture: Optional[Gesture], t: float) -> None:
        name = gesture.name if gesture else None
        if name:
            self._last_real = t
            if name != self._current:
                self._current = name
                self._hold_start = t
                self._fired = False
        elif self._last_real is None or t - self._last_real > GAP_TOLERANCE:
            self._current = None
            self._hold_start = None
            self._fired = False
            return
        else:
            name = self._current  # brief tracking gap: keep holding state
            if gesture is None:
                # Hold survives the gap, but only fire on real hand frames.
                return

        if name is None or self._hold_start is None:
            return
        held_for = t - self._hold_start
        if held_for < self.cfg["hold_ms"] / 1000.0 or self._fired:
            return
        if t < self._cooldown_until:
            return

        mapping = self.cfg["gestures"].get(name, {})
        if "mode" in mapping:
            self._enter_mode(mapping["mode"], gesture, t)
            self._fired = True
        elif "action" in mapping:
            self._fire(mapping["action"], name, t)
            self._fired = True
            self._cooldown_until = t + self.cfg["cooldown_ms"] / 1000.0

    def _fire(self, action: str, name: str, t: float) -> None:
        log.info("fire: %-12s -> %s", name, action)
        self.notify(f"{name}", action)
        try:
            if action.startswith("app:"):
                apps.launch(action[4:])
            elif action in self.cfg.get("apps", {}):
                apps.launch(self.cfg["apps"][action])
            else:
                fn = getattr(actions, action, None) or ACTIONS.get(action)
                if fn is None:
                    log.warning("Unknown action '%s' for gesture '%s'.", action, name)
                else:
                    fn()
        except Exception:  # noqa: BLE001 - the loop must survive any action error
            log.exception("Action '%s' failed", action)

    # ------------------------------------------------------------- modes
    def _enter_mode(self, mode: str, gesture: Gesture, t: float) -> None:
        self.mode = mode
        self._mode_last_match = t
        self._mode_data = {"entry_t": t}
        if mode == "volume":
            self._mode_data["entry_y"] = gesture.palm_y
            self._mode_data["entry_vol"] = audio.get_volume()
            self._mode_data["last_set"] = self._mode_data["entry_vol"]
        elif mode == "pointer":
            w, h = windows.screen_geometry()
            self._mode_data["screen"] = (w, h)
            self._mode_data["pressed"] = False
        log.info("mode: %s", mode)
        self.notify("mode", mode)

    def _in_mode(self, gesture: Optional[Gesture], t: float) -> None:
        mode = self.mode
        if gesture and gesture.name in MODE_POSES[mode]:
            self._mode_last_match = t
        elif t - self._mode_last_match > MODE_GRACE:
            self._exit_mode(t)
            return

        if mode == "pointer":
            self._pointer_frame(gesture)
        elif mode == "scroll":
            self._scroll_frame(gesture)
        elif mode == "volume":
            self._volume_frame(gesture)

    def _exit_mode(self, t: float) -> None:
        if self.mode == "pointer" and self._mode_data.get("pressed"):
            pointer.release()
        log.info("mode: off")
        self.notify("mode", "off")
        self.mode = None
        self._mode_data = {}
        self._current = None
        self._hold_start = None
        self._fired = False
        self._cooldown_until = t + self.cfg["cooldown_ms"] / 1000.0

    # --- continuous mode bodies -----------------------------------------
    def _pointer_frame(self, g: Gesture) -> None:
        if g is None:
            return
        w, h = self._mode_data["screen"]
        tip = g.index_tip
        x = self._filters["x"](tip[0], time.monotonic()) * w
        y = self._filters["y"](tip[1], time.monotonic()) * h
        pointer.move_to(x, y)
        closed = g.is_pinch_closed()
        if closed and not self._mode_data["pressed"]:
            pointer.press()
            self._mode_data["pressed"] = True
        elif not closed and self._mode_data["pressed"]:
            pointer.release()
            self._mode_data["pressed"] = False

    def _scroll_frame(self, g: Gesture) -> None:
        if g is None:
            return
        data = self._mode_data
        y = g.palm_y
        if "prev_y" in data:
            dy = data["prev_y"] - y  # hand up -> scroll up
            acc = data.get("acc", 0.0) + dy * self.cfg["scroll"]["speed"] * 10
            whole = int(acc)
            if whole:
                pointer.scroll(whole)
                acc -= whole
            data["acc"] = acc
        data["prev_y"] = y

    def _volume_frame(self, g: Gesture) -> None:
        if g is None:
            return
        data = self._mode_data
        delta = (data["entry_y"] - g.palm_y) * self.cfg["volume"]["step_pct"]
        vol = data["entry_vol"] + delta
        if abs(vol - data["last_set"]) >= 2:
            data["last_set"] = audio.set_volume(vol)


# ---------------------------------------------------------------- helpers
ACTIONS = {
    "mouse_click": pointer.click,
    "media_play_pause": audio.media_play_pause,
    "media_next": audio.media_next,
    "media_previous": audio.media_previous,
    "volume_mute": audio.toggle_mute,
    "window_next": windows.window_next,
    "window_snap_left": windows.window_snap_left,
    "window_snap_right": windows.window_snap_right,
    "window_close": windows.window_close,
    "window_minimize": windows.window_minimize,
    "workspace_next": windows.workspace_next,
    "workspace_prev": windows.workspace_prev,
    "screenshot": apps.screenshot,
}


def cv2_should_quit() -> bool:
    import cv2

    return cv2.waitKey(1) & 0xFF == ord("q")
