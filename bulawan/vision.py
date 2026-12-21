"""Webcam capture + MediaPipe hand landmark extraction.

Landmark x coordinates are mirrored (x -> 1 - x) so that every downstream
consumer works in *screen orientation*: user's right hand side == screen right.
"""

from __future__ import annotations

import logging
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

log = logging.getLogger(__name__)

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
REPO_ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = REPO_ROOT / "models" / "hand_landmarker.task"


def ensure_model(path: Path = MODEL_PATH) -> Path:
    """Download the MediaPipe hand landmarker model on first run."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    log.info("Downloading hand landmarker model (%s) ...", MODEL_URL)
    urllib.request.urlretrieve(MODEL_URL, path)  # noqa: S310 - fixed, trusted URL
    log.info("Model saved to %s", path)
    return path


@dataclass
class Hand:
    """One detected hand, ready for gesture classification."""

    landmarks: list[tuple[float, float, float]]  # mirrored, normalized coords
    handedness: str                              # "Left" / "Right" (from image, pre-mirror)
    score: float


class HandTracker:
    """Yield detected hands from the webcam, one frame at a time."""

    def __init__(self, camera_index: int = 0, num_hands: int = 1) -> None:
        model = ensure_model()
        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(model)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max(1, num_hands),
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._cap = cv2.VideoCapture(camera_index)
        if not self._cap.isOpened():
            raise RuntimeError(f"Could not open camera {camera_index}")
        self._t0 = time.monotonic()

    def frames(self) -> Iterator[tuple[float, "cv2.Mat", list[Hand] | None]]:
        """Yield ``(timestamp_sec, frame, hands)``; frame is the raw camera image."""
        while True:
            ok, frame = self._cap.read()
            if not ok:
                log.warning("Camera frame grab failed; retrying.")
                time.sleep(0.05)
                continue
            t = time.monotonic() - self._t0
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts_ms = int(t * 1000)
            result = self._landmarker.detect_for_video(mp_img, ts_ms)

            hands: list[Hand] = []
            if result.hand_landmarks:
                for lm, handed_list in zip(
                    result.hand_landmarks, result.handedness or []
                ):
                    pts = [(1.0 - p.x, p.y, p.z) for p in lm]  # mirror x
                    cat = handed_list[0] if handed_list else None
                    label = cat.category_name if cat else "?"
                    score = cat.score if cat else 0.0
                    hands.append(Hand(landmarks=pts, handedness=label, score=score))
            yield t, frame, hands

    def close(self) -> None:
        self._cap.release()
        self._landmarker.close()

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
