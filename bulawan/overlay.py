"""Desktop feedback: notifications + the OpenCV debug HUD."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .app import Bulawan
    from .gestures import Gesture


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
    from mediapipe import solutions
    from mediapipe.framework.formats import landmark_pb2

    display = cv2.flip(frame, 1)  # mirror so it matches mirrored landmarks
    if gesture is not None:
        lm_proto = landmark_pb2.NormalizedLandmarkList()
        for x, y, z in gesture.landmarks:
            lm_proto.landmark.add(x=x, y=y, z=z)
        solutions.drawing_utils.draw_landmarks(
            display, lm_proto, solutions.hands.HAND_CONNECTIONS,
            solutions.drawing_styles.get_default_hand_landmarks_style(),
            solutions.drawing_styles.get_default_hand_connections_style(),
        )

    status = f"gesture: {gesture.name if gesture else 'none'}"
    if bulawan.mode:
        status += f"   [MODE: {bulawan.mode}]"
    if bulawan._current and bulawan._hold_start is not None:
        import time

        held = min(time.monotonic() - bulawan._hold_start, 5.0)
        status += f"   hold: {held:.1f}s"
    cv2.rectangle(display, (0, 0), (display.shape[1], 34), (24, 24, 24), -1)
    cv2.putText(display, status, (10, 24), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (90, 220, 120), 2)
    cv2.imshow("Bulawan (q to quit)", display)
    return display
