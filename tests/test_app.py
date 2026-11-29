"""Uji end-to-end HTTP: halaman, frame kosong, dan alur permainan."""

from __future__ import annotations

import unittest

import cv2
import numpy as np

import app as webapp


def encode_jpeg(image: np.ndarray) -> bytes:
    ok, buffer = cv2.imencode(".jpg", image)
    assert ok
    return buffer.tobytes()


BLANK = np.zeros((480, 640, 3), dtype=np.uint8)


class TestWebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        webapp.app.config.update(TESTING=True)
        cls.client = webapp.app.test_client()

    def setUp(self) -> None:
        self.client.post("/api/game/reset")

    def test_halaman_utama(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("MediaPipe", body)
        self.assertIn("app.js", body)
        self.assertIn("Mulai main", body)

    def test_aset_statis(self):
        self.assertEqual(self.client.get("/static/js/app.js").status_code, 200)
        self.assertEqual(self.client.get("/static/css/style.css").status_code, 200)

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["model"], "hand_landmarker.task")

    def test_frame_kosong_ditolak(self):
        response = self.client.post("/api/frame", data=b"")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.get_json()["ok"])

    def test_frame_bukan_gambar_ditolak(self):
        response = self.client.post("/api/frame", data=b"bukan gambar")
        self.assertEqual(response.status_code, 400)

    def test_frame_tanpa_tangan(self):
        response = self.client.post("/api/frame", data=encode_jpeg(BLANK), content_type="image/jpeg")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["hands"], [])
        self.assertIsNone(data["primary"])
        self.assertEqual(data["stable"]["gesture"], "unknown")
        self.assertIn(data["game"]["phase"], {"idle", "countdown"})
        self.assertGreaterEqual(data["timing"]["infer_ms"], 0)

    def test_start_dan_reset_permainan(self):
        response = self.client.post("/api/game/start")
        self.assertEqual(response.status_code, 200)
        game = response.get_json()["game"]
        self.assertEqual(game["phase"], "countdown")
        self.assertEqual(game["round"], 1)

        response = self.client.post("/api/game/reset")
        self.assertEqual(response.get_json()["game"]["phase"], "idle")

    def test_detect_image(self):
        response = self.client.post(
            "/api/detect-image",
            data=encode_jpeg(BLANK),
            content_type="image/jpeg",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["hands"], [])
        self.assertEqual([data["width"], data["height"]], [640, 480])

    def test_detect_image_tanpa_data(self):
        response = self.client.post("/api/detect-image", data=b"")
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
