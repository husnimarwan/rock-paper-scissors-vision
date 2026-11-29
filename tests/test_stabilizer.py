"""Uji stabilisasi gestur antar-frame."""

from __future__ import annotations

import unittest

from rps.stabilizer import GestureStabilizer


class TestStabilizer(unittest.TestCase):
    def test_butuh_beberapa_frame_untuk_stabil(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5)
        early = [stabilizer.update("rock", now=index * 0.1) for index in range(4)]
        self.assertTrue(all(result.gesture == "unknown" for result in early))

        result = stabilizer.update("rock", now=0.4)
        self.assertEqual(result.gesture, "rock")
        self.assertTrue(result.changed)
        self.assertEqual(result.votes, 5)
        self.assertAlmostEqual(result.confidence, 1.0)

    def test_gestur_bolak_balik_tidak_dianggap_stabil(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5)
        results = [
            stabilizer.update("rock" if index % 2 == 0 else "paper", now=index * 0.1)
            for index in range(10)
        ]
        self.assertTrue(all(result.gesture == "unknown" for result in results))

    def test_gestur_dipertahankan_saat_tangan_hilang_sebentar(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5, hold=0.4)
        for index in range(5):
            stabilizer.update("scissors", now=index * 0.1)

        self.assertEqual(stabilizer.update("unknown", now=0.5).gesture, "scissors")
        self.assertEqual(stabilizer.update("unknown", now=0.7).gesture, "scissors")
        self.assertEqual(stabilizer.update("unknown", now=1.2).gesture, "unknown")

    def test_pergantian_gestur(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5)
        for index in range(6):
            stabilizer.update("rock", now=index * 0.1)
        self.assertEqual(stabilizer._stable, "rock")

        changed = False
        for index in range(6, 12):
            result = stabilizer.update("paper", now=index * 0.1)
            changed = changed or result.changed
        self.assertEqual(stabilizer._stable, "paper")
        self.assertTrue(changed)

    def test_reset(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5)
        for index in range(5):
            stabilizer.update("paper", now=index * 0.1)
        self.assertEqual(stabilizer._stable, "paper")

        stabilizer.reset()
        self.assertEqual(stabilizer.update(None, now=10.0).gesture, "unknown")

    def test_keyakinan_dalam_rentang_nol_satu(self):
        stabilizer = GestureStabilizer(window=9, min_votes=5)
        for index in range(12):
            result = stabilizer.update("rock" if index < 9 else "unknown", now=index * 0.1)
            self.assertGreaterEqual(result.confidence, 0.0)
            self.assertLessEqual(result.confidence, 1.0)


if __name__ == "__main__":
    unittest.main()
