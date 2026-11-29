"""Uji state machine permainan (best of 3)."""

from __future__ import annotations

import unittest

from rps.game import RPSGame


class FixedRng:
    """Pengganti random supaya pilihan AI bisa diprediksi."""

    def __init__(self, value: str) -> None:
        self.value = value

    def choice(self, _sequence):
        return self.value


def new_game(ai: str = "rock") -> RPSGame:
    return RPSGame(rng=FixedRng(ai))


class TestGameFlow(unittest.TestCase):
    def test_start_memulai_hitung_mundur(self):
        game = new_game()
        snapshot = game.start(now=1000.0)
        self.assertEqual(snapshot["phase"], "countdown")
        self.assertEqual(snapshot["round"], 1)
        self.assertEqual(snapshot["player_score"], 0)
        self.assertEqual(snapshot["ai_score"], 0)
        self.assertEqual(snapshot["countdown"], 3)
        self.assertEqual(snapshot["phase_ends_at"], 1003000)

    def test_gestur_diambil_setelah_hitungan_habis(self):
        game = new_game("rock")
        game.start(now=1000.0)
        self.assertEqual(game.update(1002.0, "paper")["phase"], "countdown")

        snapshot = game.update(1003.05, "paper")
        self.assertEqual(snapshot["phase"], "reveal")
        self.assertEqual(snapshot["player_gesture"], "paper")
        self.assertEqual(snapshot["ai_gesture"], "rock")
        self.assertEqual(snapshot["result"], "win")
        self.assertEqual(snapshot["player_score"], 1)
        self.assertEqual(snapshot["ai_score"], 0)
        self.assertEqual(len(snapshot["history"]), 1)

    def test_ronde_berikutnya_otomatis(self):
        game = new_game("rock")
        game.start(now=0.0)
        game.update(3.05, "paper")
        snapshot = game.update(5.75, None)
        self.assertEqual(snapshot["phase"], "countdown")
        self.assertEqual(snapshot["round"], 2)
        self.assertIsNone(snapshot["player_gesture"])

    def test_gestur_tidak_terbaca_mengulang_ronde(self):
        game = new_game()
        game.start(now=0.0)
        snapshot = game.update(3.05, "unknown")
        self.assertEqual(snapshot["phase"], "reveal")
        self.assertEqual(snapshot["result"], "retry")
        self.assertIsNone(snapshot["player_gesture"])
        self.assertEqual(snapshot["player_score"], 0)
        self.assertEqual(snapshot["ai_score"], 0)
        self.assertEqual(snapshot["history"], [])

        snapshot = game.update(4.9, None)
        self.assertEqual(snapshot["phase"], "countdown")
        self.assertEqual(snapshot["round"], 1)

    def test_seri_tidak_menambah_skor(self):
        game = new_game("rock")
        game.start(now=0.0)
        snapshot = game.update(3.05, "rock")
        self.assertEqual(snapshot["result"], "draw")
        self.assertEqual(snapshot["player_score"], 0)
        self.assertEqual(snapshot["ai_score"], 0)
        self.assertEqual(len(snapshot["history"]), 1)

    def test_pertandingan_selesai_setelah_dua_kemenangan(self):
        game = new_game("rock")
        game.start(now=0.0)

        game.update(3.05, "paper")
        snapshot = game.update(5.75, None)  # ronde 2
        self.assertEqual(snapshot["round"], 2)

        game.update(8.85, "paper")
        snapshot = game.update(11.5, None)
        self.assertEqual(snapshot["phase"], "match_over")
        self.assertTrue(snapshot["match_over"])
        self.assertEqual(snapshot["player_score"], 2)
        self.assertIn("memenangkan pertandingan", snapshot["message"])

    def test_ai_bisa_menang(self):
        game = new_game("paper")
        game.start(now=0.0)
        game.update(3.05, "rock")
        snapshot = game.update(5.75, None)
        self.assertEqual(snapshot["ai_score"], 1)

    def test_reset_mengembalikan_state_awal(self):
        game = new_game("rock")
        game.start(now=0.0)
        game.update(3.05, "paper")
        game.reset()
        snapshot = game.snapshot(now=10.0)
        self.assertEqual(snapshot["phase"], "idle")
        self.assertEqual(snapshot["player_score"], 0)
        self.assertEqual(snapshot["history"], [])
        self.assertIsNone(snapshot["phase_ends_at"])

    def test_snapshot_lengkap(self):
        game = new_game()
        snapshot = game.start(now=0.0)
        for key in (
            "phase",
            "round",
            "player_score",
            "ai_score",
            "wins_needed",
            "countdown_s",
            "phase_ends_at",
            "countdown",
            "player_gesture",
            "ai_gesture",
            "result",
            "message",
            "match_over",
            "history",
        ):
            self.assertIn(key, snapshot)


if __name__ == "__main__":
    unittest.main()
