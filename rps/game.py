"""State machine permainan gunting–batu–kertas (best of 3).

Alur: ``idle -> countdown -> reveal -> countdown -> ... -> match_over``.
Server memegang waktu, jadi browser hanya menggambar apa yang dikirim.
Satu frame kamera = satu "tick": state diperiksa setiap ada frame masuk,
dan gestur yang sudah stabil dipakai tepat saat hitungan habis.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

BEATS: dict[str, str] = {"rock": "scissors", "scissors": "paper", "paper": "rock"}

RESULT_MESSAGES: dict[str, str] = {
    "win": "Kamu menang ronde ini! 🎉",
    "lose": "AI menang ronde ini 😅",
    "draw": "Seri — tidak ada poin.",
    "retry": "Gestur belum terbaca. Ronde diulang, tunjukkan tanganmu lebih jelas.",
}


@dataclass
class RPSGame:
    """Permainan best-of-3 dengan timer berbasis jam dinding."""

    wins_needed: int = 2
    countdown_s: float = 3.0
    reveal_s: float = 2.6
    retry_reveal_s: float = 1.8
    rng: random.Random = field(default_factory=random.Random)

    phase: str = "idle"  # idle | countdown | reveal | match_over
    round: int = 1
    player_score: int = 0
    ai_score: int = 0
    phase_start: float = 0.0
    phase_end: float = 0.0
    player_gesture: str | None = None
    ai_gesture: str | None = None
    result: str | None = None
    message: str = "Tekan “Mulai main” lalu tunjukkan gesturmu saat hitungan habis."
    history: list[dict] = field(default_factory=list)

    # ---------------------------------------------------------------- kontrol
    def reset(self) -> None:
        self.phase = "idle"
        self.round = 1
        self.player_score = 0
        self.ai_score = 0
        self.phase_start = self.phase_end = 0.0
        self.player_gesture = self.ai_gesture = None
        self.result = None
        self.message = "Tekan “Mulai main” lalu tunjukkan gesturmu saat hitungan habis."
        self.history.clear()

    def start(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        self.reset()
        self._begin_countdown(now)
        return self.snapshot(now)

    @property
    def match_over(self) -> bool:
        return self.player_score >= self.wins_needed or self.ai_score >= self.wins_needed

    # ------------------------------------------------------------------ tick
    def update(self, now: float | None = None, gesture: str | None = None) -> dict:
        now = time.time() if now is None else now

        if self.phase == "countdown" and now >= self.phase_end:
            self._capture(now, gesture)
        elif self.phase == "reveal" and now >= self.phase_end:
            if self.match_over:
                self.phase = "match_over"
                self.phase_end = 0.0
                self.message = (
                    "Kamu memenangkan pertandingan! 🏆"
                    if self.player_score > self.ai_score
                    else "AI memenangkan pertandingan. Coba lagi! 🤖"
                )
            else:
                # Ronde yang gagal dibaca diulang tanpa menaikkan nomor ronde.
                if self.result != "retry":
                    self.round += 1
                self._begin_countdown(now)

        return self.snapshot(now)

    # -------------------------------------------------------------- internal
    def _begin_countdown(self, now: float) -> None:
        self.phase = "countdown"
        self.phase_start = now
        self.phase_end = now + self.countdown_s
        self.player_gesture = self.ai_gesture = None
        self.result = None
        self.message = "Siapkan gesturmu… 3, 2, 1!"

    def _capture(self, now: float, gesture: str | None) -> None:
        self.player_gesture = gesture if gesture in BEATS else None

        if self.player_gesture is None:
            self.phase = "reveal"
            self.phase_end = now + self.retry_reveal_s
            self.result = "retry"
            self.ai_gesture = None
            self.message = RESULT_MESSAGES["retry"]
            return

        self.ai_gesture = self.rng.choice(list(BEATS))
        if BEATS[self.player_gesture] == self.ai_gesture:
            self.result = "win"
            self.player_score += 1
        elif BEATS[self.ai_gesture] == self.player_gesture:
            self.result = "lose"
            self.ai_score += 1
        else:
            self.result = "draw"

        self.history.append(
            {
                "round": self.round,
                "player": self.player_gesture,
                "ai": self.ai_gesture,
                "result": self.result,
            }
        )
        self.phase = "reveal"
        self.phase_end = now + self.reveal_s
        self.message = RESULT_MESSAGES[self.result]

    # -------------------------------------------------------------- snapshot
    def snapshot(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        remaining = max(0.0, self.phase_end - now) if self.phase_end else 0.0
        return {
            "phase": self.phase,
            "round": self.round,
            "player_score": self.player_score,
            "ai_score": self.ai_score,
            "wins_needed": self.wins_needed,
            "countdown_s": self.countdown_s,
            "phase_ends_at": int(self.phase_end * 1000) if self.phase_end else None,
            "phase_remaining": round(remaining, 3),
            "countdown": int(remaining + 0.999) if self.phase == "countdown" else 0,
            "player_gesture": self.player_gesture,
            "ai_gesture": self.ai_gesture,
            "result": self.result,
            "message": self.message,
            "match_over": self.match_over,
            "history": list(self.history),
        }
