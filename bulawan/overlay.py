"""Desktop feedback: notifications + the OpenCV debug HUD."""

from __future__ import annotations

import subprocess
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Bulawan
    from .gestures import Gesture

# MediaPipe hand skeleton connections (landmark index pairs).
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),          # thumb
    (0, 5), (5, 6), (6, 7), (7, 8),          # index
    (5, 9), (9, 10), (10, 11), (11, 12),     # middle
    (9, 13), (13, 14), (14, 15), (15, 16),   # ring
    (13, 17), (17, 18), (18, 19), (19, 20),  # pinky
    (0, 17),
]

JOINT_COLOR = (120, 230, 140)
BONE_COLOR = (255, 255, 255)


def notify(title: str, body: str, timeout_ms: int = 1200) -> None:
    try:
        subprocess.Popen(
            ["notify-send", "-t", str(timeout_ms), "-a", "Bulawan", title, body],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        pass  # notifications are optional


def draw_hud(frame, gesture: "Gesture | None", bulawan: "Bulawan"):
    """Draw the hand skeleton + current gesture/mode onto the (flipped) frame."""
    import cv2

    display = cv2.flip(frame, 1)  # mirror so it matches mirrored landmarks
    h, w = display.shape[:2]

    if gesture is not None:
        pts = [(int(x * w), int(y * h)) for x, y, _ in gesture.landmarks]
        for a, b in HAND_CONNECTIONS:
            cv2.line(display, pts[a], pts[b], BONE_COLOR, 2, cv2.LINE_AA)
        for i, p in enumerate(pts):
            cv2.circle(display, p, 4, JOINT_COLOR, -1, cv2.LINE_AA)

    status = f"gesture: {gesture.name if gesture else 'none'}"
    if bulawan.mode:
        status += f"   [MODE: {bulawan.mode}]"
    if bulawan._current and bulawan._hold_start is not None:
        held = min(time.monotonic() - bulawan._hold_start, 5.0)
        status += f"   hold: {held:.1f}s"
    cv2.rectangle(display, (0, 0), (w, 34), (24, 24, 24), -1)
    cv2.putText(display, status, (10, 24), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (90, 220, 120), 2, cv2.LINE_AA)
    cv2.imshow("Bulawan (q to quit)", display)
    return display
