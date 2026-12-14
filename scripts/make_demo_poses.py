"""Regenerates backend/data/demo_poses.json, the hand poses the web backend's demo camera plays back.

The poses are real MediaPipe landmarks taken from the test fixture, so the demo exercises the same recognizer as a
webcam does. Run it after changing the fixture: python scripts/make_demo_poses.py
"""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gesture_control.custom_gestures import build_outline

FIXTURE = ROOT / "tests" / "fixtures" / "real_hand_landmarks.npz"
OUTPUT = ROOT / "backend" / "data" / "demo_poses.json"
CASES = {
    "OPEN_PALM": "OPEN_PALM|assets_right_hands|mirrored|1",
    "FIST": "FIST|assets_fist|mirrored|0",
    "PEACE": "PEACE|assets_victory|mirrored|0",
    "POINTER": "POINTER|assets_pointing_up|mirrored|0",
    "thumbs_up": "NONE|assets_thumb_up|mirrored|0",
    "thumbs_down": "NONE|gesture_recognizer_thumbs_down|mirrored|0",
}


def main() -> None:
    fixture = np.load(FIXTURE)
    poses = {}
    for key, case in CASES.items():
        world = fixture[f"{case}|world"].astype(float)
        image = fixture[f"{case}|image"].astype(float)
        aspect = float(fixture[f"{case}|aspect"])
        flat = image[:, :2] * (aspect, 1.0)
        # Centred on the palm and scaled to unit height, in aspect-corrected space. The demo camera places the
        # hand in its own frame from there, so the hand keeps its true proportions in a frame of any shape.
        palm = flat[[0, 5, 9, 13, 17]].mean(axis=0)
        height = float(flat[:, 1].max() - flat[:, 1].min())
        shape = (flat - palm) / height
        depth = image[:, 2] / height
        poses[key] = {
            "shape": [[round(float(x), 5), round(float(y), 5), round(float(z), 5)] for (x, y), z in zip(shape, depth)],
            "world": [[round(float(v), 6) for v in point] for point in world],
            "outline": build_outline([flat]),
        }
    OUTPUT.parent.mkdir(exist_ok=True)
    data = {"source": "tests/fixtures/real_hand_landmarks.npz", "poses": poses}
    OUTPUT.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
