# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Autonomous System <<
# ==============================================================================
# PROJECT J.A.R.V.I.S — AI HAND GESTURE WORKSTATION
# AUTHOR / CREATOR: Soumya Shrichandani
# COPYRIGHT (C) 2026 SOUMYA SHRICHANDANI. ALL RIGHTS RESERVED.
# ==============================================================================

from __future__ import annotations

from pathlib import Path
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


class HandTracker:
    """
    High-Performance MediaPipe Hand Landmarker.
    Uses VIDEO mode with strict monotonic timestamping and optimized single-hand
    tracking for smooth inference with zero flickering.
    """

    def __init__(self, model_path: str = "hand_landmarker.task"):
        pkg_dir = Path(__file__).resolve().parent.parent
        repo_dir = pkg_dir.parent
        candidate_paths = [
            pkg_dir / model_path,
            Path(model_path),
            repo_dir / model_path,
        ]
        resolved = None
        for p in candidate_paths:
            if p.exists():
                resolved = str(p.resolve())
                break
        if not resolved:
            raise FileNotFoundError(
                f"Hand landmarker model '{model_path}' not found in {pkg_dir} or {repo_dir}"
            )
        self.model_path = resolved

        base_options = python.BaseOptions(model_asset_path=self.model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)
        self.last_timestamp_ms = -1

    def __enter__(self) -> "HandTracker":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        """Releases underlying MediaPipe native resources cleanly."""
        lm = getattr(self, "landmarker", None)
        if lm is not None:
            self.landmarker = None
            try:
                lm.close()
            except Exception as exc:
                print(f"[HandTracker] Close warning: {exc}")

    def process(self, image_rgb, timestamp_ms):
        """
        Process a frame with monotonic timestamp guard.
        :param image_rgb: OpenCV Image (RGB)
        :param timestamp_ms: Current monotonic timestamp in milliseconds
        :return: Detection result
        """
        if self.landmarker is None:
            raise RuntimeError("HandTracker has been closed.")
        ts = int(timestamp_ms)
        if ts <= self.last_timestamp_ms:
            ts = self.last_timestamp_ms + 1
        self.last_timestamp_ms = ts

        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)
        return self.landmarker.detect_for_video(mp_image, ts)
