"""Uji klasifikasi gestur pada landmark asli MediaPipe."""

from __future__ import annotations

import math
import unittest

from rps.classifier import FINGER_JOINTS, classify
from tests import fixtures


def rotate(points, degrees: float):
    """Putar landmark mengelilingi pergelangan (titik 0)."""
    angle = math.radians(degrees)
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    wx, wy = points[0]
    rotated = []
    for x, y in points:
        dx, dy = x - wx, y - wy
        rotated.append((wx + dx * cos_a - dy * sin_a, wy + dx * sin_a + dy * cos_a))
    return rotated


def scale(points, factor: float):
    """Perbesar/mperkecil landmark dari pergelangan."""
    wx, wy = points[0]
    return [(wx + (x - wx) * factor, wy + (y - wy) * factor) for x, y in points]


class TestRealLandmarks(unittest.TestCase):
    def test_fist_is_rock(self):
        result = classify(fixtures.load_landmarks(fixtures.FIST))
        self.assertEqual(result.gesture, "rock")
        self.assertEqual(result.label, "Batu")
        self.assertGreater(result.confidence, 0.9)
        self.assertFalse(any(result.fingers[name].extended for name in FINGER_JOINTS))

    def test_victory_is_scissors(self):
        result = classify(fixtures.load_landmarks(fixtures.VICTORY))
        self.assertEqual(result.gesture, "scissors")
        self.assertTrue(result.fingers["index"].extended)
        self.assertTrue(result.fingers["middle"].extended)
        self.assertFalse(result.fingers["ring"].extended)
        self.assertFalse(result.fingers["pinky"].extended)
        self.assertGreater(result.confidence, 0.9)

    def test_open_hands_are_paper(self):
        for name in (fixtures.OPEN_RIGHT, fixtures.OPEN_LEFT, fixtures.OPEN_ROTATED):
            with self.subTest(fixture=name):
                result = classify(fixtures.load_landmarks(name))
                self.assertEqual(result.gesture, "paper")
                self.assertGreater(result.confidence, 0.95)
                self.assertTrue(all(state.extended for state in result.fingers.values()))

    def test_thumb_up_is_unknown(self):
        for name in (fixtures.THUMB_UP, "thumb_up_rotated_landmarks.pbtxt"):
            with self.subTest(fixture=name):
                result = classify(fixtures.load_landmarks(name))
                self.assertEqual(result.gesture, "unknown")
                self.assertIn("jempol", result.reason.lower())
                self.assertEqual(result.confidence, 0.0)

    def test_pointing_up_is_unknown(self):
        for name in ("pointing_up_landmarks.pbtxt", "pointing_up_rotated_landmarks.pbtxt"):
            with self.subTest(fixture=name):
                result = classify(fixtures.load_landmarks(name))
                self.assertEqual(result.gesture, "unknown")
                self.assertIn("1 jari", result.reason)

    def test_kepalan_longgar_dari_foto_asli(self):
        # Foto kepalan yang dilihat dari samping: rasio kelingking tinggi
        # (0.87) karena tulang saling menutupi, tetapi sudut sendinya 123°.
        points = fixtures.load_json_landmarks("loose_fist_landmarks.json")
        result = classify(points)
        self.assertGreater(result.fingers["pinky"].ratio, 0.78)
        self.assertLess(result.fingers["pinky"].angle, 145)
        self.assertEqual(result.gesture, "rock")
        self.assertGreater(result.confidence, 0.9)

    def test_kepalan_dengan_jempol_keluar_tetap_batu(self):
        points = list(fixtures.load_landmarks(fixtures.FIST))
        wx, wy = points[0]
        vx, vy = points[5][0] - wx, points[5][1] - wy
        # Jempol ke samping (tegak lurus telapak), sedikit lebih jauh dari
        # ruas telunjuk — bukan menjulang seperti thumbs up.
        points[4] = (wx - vy * 1.05, wy + vx * 1.05)
        result = classify(points)
        self.assertEqual(result.gesture, "rock")


class TestInvarian(unittest.TestCase):
    def test_rotasi_tidak_mengubah_gestur(self):
        for name, expected in (
            (fixtures.FIST, "rock"),
            (fixtures.VICTORY, "scissors"),
            (fixtures.OPEN_RIGHT, "paper"),
        ):
            points = fixtures.load_landmarks(name)
            for degrees in (-90, -35, 35, 90, 150):
                with self.subTest(fixture=name, degrees=degrees):
                    self.assertEqual(classify(rotate(points, degrees)).gesture, expected)

    def test_skala_tidak_mengubah_gestur(self):
        for name, expected in (
            (fixtures.FIST, "rock"),
            (fixtures.VICTORY, "scissors"),
            (fixtures.OPEN_RIGHT, "paper"),
        ):
            points = fixtures.load_landmarks(name)
            for factor in (0.25, 0.6, 2.5, 6.0):
                with self.subTest(fixture=name, factor=factor):
                    self.assertEqual(classify(scale(points, factor)).gesture, expected)

    def test_skor_gestur_selalu_antara_nol_dan_satu(self):
        for name in (fixtures.FIST, fixtures.VICTORY, fixtures.OPEN_RIGHT, fixtures.THUMB_UP):
            result = classify(fixtures.load_landmarks(name))
            for gesture, score in result.scores.items():
                self.assertGreaterEqual(score, 0.0, gesture)
                self.assertLessEqual(score, 1.0, gesture)


class TestValidasi(unittest.TestCase):
    def test_jumlah_landmark_salah(self):
        with self.assertRaises(ValueError):
            classify([(0.0, 0.0)] * 20)

    def test_alasan_unknown_menyebut_jumlah_jari(self):
        # Tiga jari terentang: telunjuk, tengah, manis (kelingking dilipat).
        points = list(fixtures.load_landmarks(fixtures.OPEN_RIGHT))
        mcp, _pip, _dip, tip = FINGER_JOINTS["pinky"]
        points[tip] = points[mcp]
        result = classify(points)
        self.assertEqual(result.gesture, "unknown")
        self.assertIn("3 jari", result.reason)


if __name__ == "__main__":
    unittest.main()
