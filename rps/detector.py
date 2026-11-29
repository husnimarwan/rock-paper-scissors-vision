"""Pembungkus MediaPipe HandLandmarker.

Dua instance dipakai:
- **VIDEO** untuk stream webcam (tracking antar-frame, lebih halus).
- **IMAGE** untuk gambar diam, dibuat malas saat pertama dibutuhkan.

Keduanya tidak thread-safe, jadi setiap akses dilindungi lock. Instance
dibuat sekali dan dipakai bersama seluruh request Flask.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from math import dist
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = ROOT / "models" / "hand_landmarker.task"


@dataclass(frozen=True)
class Hand:
    """Satu tangan terdeteksi dalam koordinat ternormalisasi."""

    landmarks: tuple[tuple[float, float, float], ...]
    label: str  # "Left" / "Right" menurut kamera (bukan cermin)
    score: float  # keyakinan handedness 0..1
    scale: float  # ukuran telapak (pergelangan -> MCP tengah), normalisasi

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "score": round(self.score, 4),
            "scale": round(self.scale, 5),
            "landmarks": [[round(x, 5), round(y, 5), round(z, 5)] for x, y, z in self.landmarks],
        }


class HandDetector:
    """Deteksi 21 landmark tangan pada frame RGB."""

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL,
        num_hands: int = 2,
        min_detection_confidence: float = 0.5,
        min_presence_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
    ) -> None:
        self.model_path = Path(model_path)
        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"Model tidak ditemukan: {self.model_path}\n"
                "Unduh dengan perintah di README bagian 'Model'."
            )

        self.num_hands = num_hands
        self.min_detection_confidence = min_detection_confidence
        self.min_presence_confidence = min_presence_confidence
        self.min_tracking_confidence = min_tracking_confidence

        self._lock = threading.Lock()
        self._last_timestamp_ms = 0
        self._landmarker = vision.HandLandmarker.create_from_options(self._options(vision.RunningMode.VIDEO))

        self._image_lock = threading.Lock()
        self._image_landmarker = None

    def _options(self, running_mode) -> vision.HandLandmarkerOptions:
        return vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=running_mode,
            num_hands=self.num_hands,
            min_hand_detection_confidence=self.min_detection_confidence,
            min_hand_presence_confidence=self.min_presence_confidence,
            min_tracking_confidence=self.min_tracking_confidence,
        )

    def detect(self, rgb: np.ndarray) -> list[Hand]:
        """Inferensi pada frame video RGB uint8 (H, W, 3)."""
        image = self._to_mp_image(rgb)
        with self._lock:
            # Timestamp wajib naik ketat; pakai jam monotonik agar aman.
            timestamp_ms = max(int(time.monotonic() * 1000), self._last_timestamp_ms + 1)
            self._last_timestamp_ms = timestamp_ms
            result = self._landmarker.detect_for_video(image, timestamp_ms)
        return self._to_hands(result)

    def detect_image(self, rgb: np.ndarray) -> list[Hand]:
        """Inferensi pada satu gambar diam (tanpa state tracking)."""
        image = self._to_mp_image(rgb)
        with self._image_lock:
            if self._image_landmarker is None:
                self._image_landmarker = vision.HandLandmarker.create_from_options(
                    self._options(vision.RunningMode.IMAGE)
                )
            result = self._image_landmarker.detect(image)
        return self._to_hands(result)

    @staticmethod
    def _to_mp_image(rgb: np.ndarray) -> mp.Image:
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError(f"butuh array RGB (H, W, 3), dapat {rgb.shape}")
        if rgb.dtype != np.uint8:
            raise ValueError(f"butuh uint8, dapat {rgb.dtype}")
        return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))

    def _to_hands(self, result) -> list[Hand]:
        hands: list[Hand] = []
        for index, landmarks in enumerate(result.hand_landmarks):
            handedness = result.handedness[index][0] if index < len(result.handedness) else None
            points = tuple((float(p.x), float(p.y), float(p.z)) for p in landmarks)
            hands.append(
                Hand(
                    landmarks=points,
                    label=handedness.category_name if handedness else "Unknown",
                    score=float(handedness.score) if handedness else 0.0,
                    scale=dist(points[0][:2], points[9][:2]),
                )
            )
        return hands

    def close(self) -> None:
        self._landmarker.close()
        if self._image_landmarker is not None:
            self._image_landmarker.close()
