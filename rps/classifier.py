"""Klasifikasi gestur gunting–batu–kertas dari 21 landmark tangan.

Pendekatan *rule-based* dan *scale-invariant*. Setiap jari dinilai dengan dua
geometri sekaligus:

1. **Rasio ekstensi** — jarak MCP→TIP dibagi total panjang tulang
   (MCP→PIP→DIP→TIP). Jari lurus ≈ 0.95–1.00, jari terlipat ≈ 0.20–0.50.
2. **Sudut sendi PIP** — sudut antara MCP–PIP dan TIP–PIP. Jari lurus
   ≈ 165–180°, jari terlipat ≈ 5–120°.

Jari dianggap terentang hanya bila **keduanya** terpenuhi. Syarat ganda ini
penting: pada kepalan yang dilihat dari samping, rasio bisa naik sampai ~0.85
karena tulang saling menutupi, tetapi sudut sendinya tetap kecil. Dengan
kedua ukuran, kepalan longgar tidak salah dibaca sebagai jari terbuka.

Ambang dikalibrasi pada landmark asli keluaran MediaPipe (tests/data/):
telapak terbuka sudut 170–180°, kepalan 5–43°, gunting 175–178° (telunjuk &
tengah) vs 3–20° (manis & kelingking).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, degrees, dist
from typing import Mapping, Sequence

Point = Sequence[float]

GESTURES = ("rock", "paper", "scissors")

GESTURE_LABELS: Mapping[str, str] = {
    "rock": "Batu",
    "paper": "Kertas",
    "scissors": "Gunting",
    "unknown": "Belum terbaca",
}

GESTURE_EMOJI: Mapping[str, str] = {
    "rock": "✊",
    "paper": "✋",
    "scissors": "✌️",
    "unknown": "🤔",
}

FINGER_LABELS: Mapping[str, str] = {
    "thumb": "Jempol",
    "index": "Telunjuk",
    "middle": "Tengah",
    "ring": "Manis",
    "pinky": "Kelingking",
}

# (MCP, PIP, DIP, TIP) — indeks landmark MediaPipe Hands.
FINGER_JOINTS: Mapping[str, tuple[int, int, int, int]] = {
    "thumb": (1, 2, 3, 4),
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}

# Empat jari yang menentukan gestur; jempol hanya informasi tambahan.
DECIDING_FINGERS = ("index", "middle", "ring", "pinky")

# Pemetaan ratio -> skor 0..1. Di bawah LOW dianggap pasti terlipat,
# di atas HIGH dianggap pasti terentang.
LOW_RATIO = 0.50
HIGH_RATIO = 0.90
EXTENDED_RATIO = 0.78

# Pemetaan sudut PIP (derajat) -> skor 0..1.
LOW_ANGLE = 115.0
HIGH_ANGLE = 175.0
EXTENDED_ANGLE = 145.0

THUMB_EXTENDED_RATIO = 0.85
THUMB_EXTENDED_ANGLE = 140.0
THUMB_HIGH_RATIO = 0.97

# Jempol "menjulang" (thumbs up) dibedakan dari kepalan biasa lewat seberapa
# jauh ujung jempol melewati ruas telunjuk, relatif terhadap pergelangan.
# Fixture asli: kepalan 0.93, thumbs up 1.48, kertas 1.19.
THUMB_UP_REACH = 1.2


@dataclass(frozen=True)
class FingerState:
    """Kondisi satu jari pada satu frame."""

    name: str
    ratio: float  # rasio ekstensi mentah (0..1)
    angle: float  # sudut sendi PIP dalam derajat (0..180)
    extension: float  # skor gabungan 0..1 untuk bar UI
    extended: bool

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "ratio": round(self.ratio, 4),
            "angle": round(self.angle, 1),
            "extension": round(self.extension, 4),
            "extended": self.extended,
        }


@dataclass(frozen=True)
class GestureResult:
    """Hasil klasifikasi satu tangan."""

    gesture: str
    label: str
    confidence: float
    fingers: dict[str, FingerState]
    scores: dict[str, float]
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "gesture": self.gesture,
            "label": self.label,
            "confidence": round(self.confidence, 4),
            "fingers": {name: state.to_dict() for name, state in self.fingers.items()},
            "scores": {name: round(value, 4) for name, value in self.scores.items()},
            "reason": self.reason,
        }


def _dist2d(a: Point, b: Point) -> float:
    return dist((a[0], a[1]), (b[0], b[1]))


def _angle_at(a: Point, vertex: Point, c: Point) -> float:
    """Sudut di ``vertex`` antara vektor vertex→a dan vertex→c (derajat)."""
    ax, ay = a[0] - vertex[0], a[1] - vertex[1]
    cx, cy = c[0] - vertex[0], c[1] - vertex[1]
    length_a = (ax * ax + ay * ay) ** 0.5
    length_c = (cx * cx + cy * cy) ** 0.5
    if length_a < 1e-9 or length_c < 1e-9:
        return 0.0
    cosine = (ax * cx + ay * cy) / (length_a * length_c)
    return degrees(acos(max(-1.0, min(1.0, cosine))))


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _finger_state(name: str, points: Sequence[Point]) -> FingerState:
    mcp, pip, dip, tip = FINGER_JOINTS[name]
    chain = _dist2d(points[mcp], points[pip]) + _dist2d(points[pip], points[dip]) + _dist2d(points[dip], points[tip])
    direct = _dist2d(points[mcp], points[tip])
    angle = _angle_at(points[mcp], points[pip], points[tip])

    if chain <= 1e-9:
        return FingerState(name=name, ratio=0.0, angle=angle, extension=0.0, extended=False)

    ratio = _clamp(direct / chain)
    is_thumb = name == "thumb"
    high_ratio = THUMB_HIGH_RATIO if is_thumb else HIGH_RATIO
    ratio_threshold = THUMB_EXTENDED_RATIO if is_thumb else EXTENDED_RATIO
    angle_threshold = THUMB_EXTENDED_ANGLE if is_thumb else EXTENDED_ANGLE

    ratio_score = _clamp((ratio - LOW_RATIO) / (high_ratio - LOW_RATIO))
    angle_score = _clamp((angle - LOW_ANGLE) / (HIGH_ANGLE - LOW_ANGLE))
    extended = ratio >= ratio_threshold and angle >= angle_threshold

    return FingerState(
        name=name,
        ratio=ratio,
        angle=angle,
        extension=min(ratio_score, angle_score),
        extended=extended,
    )


def _score(fingers: Mapping[str, FingerState]) -> dict[str, float]:
    """Skor kemiripan tiap gestur (0..1) dari skor ekstensi jari."""
    s = {name: fingers[name].extension for name in DECIDING_FINGERS}
    index_middle = (s["index"] + s["middle"]) / 2
    ring_pinky = (s["ring"] + s["pinky"]) / 2
    all_fingers = sum(s.values()) / 4
    return {
        "rock": 1.0 - all_fingers,
        "paper": all_fingers,
        "scissors": index_middle * (1.0 - ring_pinky),
    }


def classify(landmarks: Sequence[Point]) -> GestureResult:
    """Klasifikasikan satu tangan dari 21 landmark ternormalisasi.

    ``landmarks`` berisi 21 titik ``(x, y, z)`` dengan koordinat ternormalisasi
    (0..1) seperti keluaran MediaPipe HandLandmarker. ``z`` tidak dipakai:
    kedalamannya relatif dan lebih berisik daripada geometri 2D.
    """
    if len(landmarks) != 21:
        raise ValueError(f"butuh 21 landmark, dapat {len(landmarks)}")

    fingers = {name: _finger_state(name, landmarks) for name in FINGER_JOINTS}
    scores = _score(fingers)
    ext = {name: fingers[name].extended for name in DECIDING_FINGERS}
    count = sum(ext.values())

    wrist_to_index = _dist2d(landmarks[0], landmarks[5])
    thumb_reach = _dist2d(landmarks[0], landmarks[4]) / wrist_to_index if wrist_to_index > 1e-9 else 0.0
    thumb_up = fingers["thumb"].extended and thumb_reach >= THUMB_UP_REACH

    if count == 0 and not thumb_up:
        gesture = "rock"
        confidence = scores["rock"]
        reason = "Semua jari terlipat membentuk kepalan."
    elif count == 0 and thumb_up:
        gesture = "unknown"
        confidence = 0.0
        reason = "Hanya jempol yang terentang (thumbs up) — bukan batu, kertas, atau gunting."
    elif count == 4:
        gesture = "paper"
        confidence = scores["paper"]
        reason = "Semua jari terentang."
    elif ext["index"] and ext["middle"] and not ext["ring"] and not ext["pinky"]:
        gesture = "scissors"
        confidence = scores["scissors"]
        reason = "Telunjuk dan tengah terentang, manis dan kelingking terlipat."
    else:
        gesture = "unknown"
        confidence = 0.0
        names = ", ".join(FINGER_LABELS[name].lower() for name in DECIDING_FINGERS if ext[name])
        reason = f"{count} jari terentang ({names}) — bukan pola batu, kertas, atau gunting."

    return GestureResult(
        gesture=gesture,
        label=GESTURE_LABELS[gesture],
        confidence=_clamp(confidence),
        fingers=fingers,
        scores=scores,
        reason=reason,
    )
