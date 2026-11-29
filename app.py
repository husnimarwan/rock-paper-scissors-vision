"""Server web RockPaperScissorsCV.

Browser mengambil frame webcam, mengirimnya sebagai JPEG ke ``/api/frame``;
server menjalankan MediaPipe HandLandmarker, mengklasifikasi gestur, dan
menggerakkan state machine permainan. Balasannya berisi landmark, gestur,
dan keadaan permainan yang langsung digambar di halaman.

Jalankan:
    .venv\\Scripts\\python.exe app.py            # http://127.0.0.1:5000
    .venv\\Scripts\\python.exe app.py --port 8000 --open
"""

from __future__ import annotations

import argparse
import logging
import os
import platform
import threading
import time
import webbrowser
from dataclasses import asdict
from pathlib import Path

# Diredam sebelum mediapipe diimpor: log C++ LiteRT cukup berisik di terminal.
os.environ.setdefault("GLOG_minloglevel", "2")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from flask import Flask, jsonify, render_template, request  # noqa: E402

from rps.classifier import classify  # noqa: E402
from rps.detector import DEFAULT_MODEL, HandDetector  # noqa: E402
from rps.game import RPSGame  # noqa: E402
from rps.stabilizer import GestureStabilizer  # noqa: E402

ROOT = Path(__file__).resolve().parent
MAX_FRAME_BYTES = 4 * 1024 * 1024  # 4 MB, cukup untuk JPEG 640x480

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_FRAME_BYTES
app.config["JSON_SORT_KEYS"] = False
# Template ikut berubah tanpa restart saat mengedit index.html.
app.config["TEMPLATES_AUTO_RELOAD"] = True

logging.getLogger("werkzeug").setLevel(logging.WARNING)
log = logging.getLogger("rps")

game = RPSGame()
stabilizer = GestureStabilizer()
game_lock = threading.Lock()

_detector: HandDetector | None = None
_detector_lock = threading.Lock()


def get_detector() -> HandDetector:
    """Muat model sekali saja, aman dipanggil dari beberapa thread."""
    global _detector
    if _detector is None:
        with _detector_lock:
            if _detector is None:
                started = time.perf_counter()
                _detector = HandDetector()
                log.info("HandLandmarker siap dalam %.0f ms", (time.perf_counter() - started) * 1000)
    return _detector


@app.after_request
def no_cache(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def api_health():
    model = DEFAULT_MODEL
    return jsonify(
        ok=model.is_file(),
        model=model.name,
        model_path=str(model),
        model_size_mb=round(model.stat().st_size / 1e6, 2) if model.is_file() else None,
        mediapipe=_module_version("mediapipe"),
        opencv=cv2.__version__,
        python=platform.python_version(),
        platform=platform.system(),
    )


@app.post("/api/frame")
def api_frame():
    data = request.get_data(cache=False)
    if not data:
        return jsonify(ok=False, error="Frame kosong."), 400

    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        return jsonify(ok=False, error="Data bukan gambar JPEG/PNG yang valid."), 400

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    started = time.perf_counter()
    try:
        hands = get_detector().detect(rgb)
    except Exception:  # noqa: BLE001 - laporkan ke UI, jangan matikan server
        log.exception("Inferensi gagal")
        return jsonify(ok=False, error="Gagal menjalankan deteksi MediaPipe."), 500
    infer_ms = (time.perf_counter() - started) * 1000

    payload = [_hand_payload(hand) for hand in hands]
    primary = max(payload, key=lambda item: item["hand"]["scale"]) if payload else None
    gesture = primary["gesture"]["gesture"] if primary else "unknown"

    stable = stabilizer.update(gesture, time.monotonic())
    with game_lock:
        snapshot = game.update(time.time(), stable.gesture)

    return jsonify(
        ok=True,
        hands=payload,
        primary=primary,
        stable=asdict(stable),
        game=snapshot,
        timing={
            "infer_ms": round(infer_ms, 1),
            "frame_size": [image.shape[1], image.shape[0]],
            "server_time": round(time.time() * 1000),
        },
    )


@app.post("/api/detect-image")
def api_detect_image():
    """Deteksi satu gambar diam (untuk uji tanpa webcam)."""
    data = request.get_data(cache=False)
    if not data and "image" in request.files:
        data = request.files["image"].read()
    if not data:
        return jsonify(ok=False, error="Tidak ada gambar yang dikirim."), 400

    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        return jsonify(ok=False, error="Data bukan gambar yang valid."), 400

    started = time.perf_counter()
    hands = get_detector().detect_image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    payload = [_hand_payload(hand) for hand in hands]

    return jsonify(
        ok=True,
        hands=payload,
        width=image.shape[1],
        height=image.shape[0],
        timing={"infer_ms": round((time.perf_counter() - started) * 1000, 1)},
    )


@app.post("/api/game/start")
def api_game_start():
    with game_lock:
        stabilizer.reset()
        snapshot = game.start(time.time())
    return jsonify(ok=True, game=snapshot)


@app.post("/api/game/reset")
def api_game_reset():
    with game_lock:
        stabilizer.reset()
        game.reset()
        snapshot = game.snapshot(time.time())
    return jsonify(ok=True, game=snapshot)


@app.errorhandler(413)
def too_large(_error):
    return jsonify(ok=False, error="Frame terlalu besar."), 413


def _hand_payload(hand) -> dict:
    result = classify(hand.landmarks)
    return {"hand": hand.to_dict(), "gesture": result.to_dict()}


def _module_version(name: str) -> str:
    from importlib.metadata import version

    try:
        return version(name)
    except Exception:  # noqa: BLE001
        return "?"


def main() -> None:
    parser = argparse.ArgumentParser(description="RockPaperScissorsCV web server")
    parser.add_argument("--host", default="127.0.0.1", help="alamat bind (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="port (default 5000)")
    parser.add_argument("--open", action="store_true", help="buka browser otomatis")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s %(message)s", datefmt="%H:%M:%S")

    if not DEFAULT_MODEL.is_file():
        log.error("Model tidak ditemukan: %s", DEFAULT_MODEL)
        log.error("Unduh dengan perintah di README bagian 'Model'.")
        raise SystemExit(1)

    log.info("Memuat model MediaPipe…")
    get_detector()

    url = f"http://{args.host}:{args.port}/"
    log.info("RockPaperScissorsCV siap di %s", url)
    log.info("Tekan Ctrl+C untuk berhenti.")

    if args.open:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    app.run(host=args.host, port=args.port, threaded=True, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
