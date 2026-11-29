"""Stabilisasi gestur antar-frame.

Klasifikasi per frame selalu bergetar sedikit (noise landmark, gerakan
tangan). Gestur baru dianggap sah hanya kalau muncul konsisten pada
beberapa frame terakhir, sehingga label di UI dan gestur yang dipakai
saat "capture" tidak berkedip.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
from time import monotonic


@dataclass(frozen=True)
class StableGesture:
    """Gestur yang sudah distabilkan beserta tingkat keyakinannya."""

    gesture: str
    confidence: float
    votes: int
    total: int
    changed: bool


class GestureStabilizer:
    """Voting mayoritas pada jendela waktu pendek.

    Parameter
    ---------
    window:
        Jumlah frame terakhir yang dipertimbangkan.
    min_votes:
        Minimal suara untuk sebuah gestur agar dianggap stabil.
    max_age:
        Umur maksimum frame (detik) yang masih dihitung.
    hold:
        Berapa lama gestur stabil terakhir dipertahankan ketika tangan
        sempat tidak terbaca (mis. satu-dua frame gagal deteksi).
    """

    def __init__(self, window: int = 9, min_votes: int = 5, max_age: float = 0.7, hold: float = 0.4):
        self.window = window
        self.min_votes = min_votes
        self.max_age = max_age
        self.hold = hold
        self._frames: deque[tuple[str, float]] = deque(maxlen=window)
        self._stable = "unknown"
        self._stable_at = 0.0
        self._confidence = 0.0

    def reset(self) -> None:
        self._frames.clear()
        self._stable = "unknown"
        self._stable_at = 0.0
        self._confidence = 0.0

    def update(self, gesture: str | None, now: float | None = None) -> StableGesture:
        now = monotonic() if now is None else now
        self._frames.append((gesture or "unknown", now))

        # Buang frame yang terlalu tua (mis. kamera sempat macet).
        while self._frames and now - self._frames[0][1] > self.max_age:
            self._frames.popleft()

        counts = Counter(g for g, _ in self._frames if g != "unknown")
        total = len(self._frames)
        candidate, votes = ("unknown", 0)
        if counts:
            candidate, votes = counts.most_common(1)[0]

        previous = self._stable
        if votes >= self.min_votes and votes >= 0.6 * total:
            self._stable = candidate
            self._stable_at = now
            self._confidence = votes / total if total else 0.0
        elif previous != "unknown" and now - self._stable_at <= self.hold:
            # Pertahankan gestur terakhir sebentar supaya tidak berkedip.
            decay = 1.0 - (now - self._stable_at) / max(self.hold, 1e-6)
            self._confidence = max(0.0, min(self._confidence, decay))
        else:
            self._stable = "unknown"
            self._confidence = 0.0

        return StableGesture(
            gesture=self._stable,
            confidence=round(self._confidence, 4),
            votes=votes,
            total=total,
            changed=self._stable != previous,
        )
