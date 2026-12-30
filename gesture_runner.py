"""
JARVIS - Standalone Hand Gesture Controller Runner
Launched by hand_gesture.py in a dedicated process for MediaPipe + OpenCV stability.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

base_dir = Path(__file__).resolve().parent
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))


if __name__ == "__main__":
    try:
        from gesture_v3.core.system import SystemController

        controller = SystemController()
        controller.run()
    except KeyboardInterrupt:
        print("[HandGesture] Stopped by user.")
    except Exception as exc:
        print(f"[HandGesture] Fatal error: {exc}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
