"""Fixture landmark asli dari repo MediaPipe (Apache-2.0).

File di tests/data/ adalah keluaran HandLandmarker untuk gambar uji milik
Google. Dipakai agar aturan klasifikasi diuji pada geometri nyata, bukan
hanya pada landmark sintetis.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"

_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def load_landmarks(name: str) -> list[tuple[float, float]]:
    """Baca 21 landmark (x, y) pertama dari file .pbtxt/.prototxt."""
    text = (DATA_DIR / name).read_text(encoding="utf-8")
    xs = re.findall(rf"x:\s*({_NUMBER})", text)[:21]
    ys = re.findall(rf"y:\s*({_NUMBER})", text)[:21]
    if len(xs) != 21 or len(ys) != 21:
        raise ValueError(f"{name}: landmark tidak lengkap ({len(xs)} x, {len(ys)} y)")
    return [(float(x), float(y)) for x, y in zip(xs, ys)]


def load_json_landmarks(name: str) -> list[tuple[float, float]]:
    """Baca landmark dari fixture JSON (hasil inferensi pada foto nyata)."""
    data = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    points = [(float(point[0]), float(point[1])) for point in data["landmarks"]]
    if len(points) != 21:
        raise ValueError(f"{name}: butuh 21 landmark, dapat {len(points)}")
    return points


FIST = "fist_landmarks.pbtxt"  # ✊ batu
VICTORY = "victory_landmarks.pbtxt"  # ✌️ gunting
THUMB_UP = "thumb_up_landmarks.pbtxt"  # 👍 bukan gestur RPS
OPEN_RIGHT = "expected_right_up_hand_landmarks.prototxt"  # ✋ kertas
OPEN_LEFT = "expected_left_up_hand_landmarks.prototxt"  # ✋ kertas
OPEN_ROTATED = "expected_right_up_hand_rotated_landmarks.prototxt"  # ✋ kertas miring
