"""Verifikasi cepat environment proyek RockPaperScissorsCV.

Jalankan dengan venv proyek ini:
    .venv\\Scripts\\python.exe check_setup.py
    .venv\\Scripts\\python.exe check_setup.py --camera   # sekalian tes webcam

Yang diperiksa: versi Python, paket inti, file model, dan inferensi
HandLandmarker pada gambar kosong (atau frame webcam kalau --camera).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "hand_landmarker.task"


def main() -> int:
    parser = argparse.ArgumentParser(description="Cek kesiapan environment RPS CV")
    parser.add_argument("--camera", action="store_true", help="tes webcam + deteksi tangan")
    parser.add_argument("--index", type=int, default=0, help="indeks kamera (default 0)")
    args = parser.parse_args()

    ok = True
    print("=" * 58)
    print(" RockPaperScissorsCV - environment check")
    print("=" * 58)

    # 1) Python
    print(f"python        : {sys.version.split()[0]}  ({sys.executable})")
    if sys.version_info < (3, 10):
        print("  [!] butuh Python >= 3.10")
        ok = False

    # 2) Paket (versi lewat importlib.metadata, bukan __version__ yang sudah usang)
    from importlib.metadata import PackageNotFoundError, version

    for module_name, dist_name in (
        ("numpy", "numpy"),
        ("cv2", "opencv-contrib-python"),
        ("flask", "flask"),
        ("mediapipe", "mediapipe"),
    ):
        try:
            __import__(module_name)
            print(f"{dist_name:<22} : {version(dist_name)}")
        except (ImportError, PackageNotFoundError) as exc:
            print(f"{dist_name:<22} : GAGAL -> {exc}")
            ok = False

    # 3) Model
    if not MODEL.is_file():
        print(f"model         : TIDAK ADA -> {MODEL}")
        print("  unduh: lihat bagian 'Model' di README.md")
        return 1
    print(f"model         : {MODEL.name} ({MODEL.stat().st_size / 1e6:.1f} MB)")

    # 4) Inferensi
    import numpy as np
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(MODEL)),
        num_hands=2,
        running_mode=vision.RunningMode.IMAGE,
    )
    with vision.HandLandmarker.create_from_options(options) as landmarker:
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        result = landmarker.detect(_to_mp_image(blank))
        print(f"inferensi     : OK (tangan terdeteksi pada gambar kosong: {len(result.hand_landmarks)})")

        if args.camera:
            import cv2

            cap = cv2.VideoCapture(args.index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                print(f"webcam        : GAGAL dibuka (index {args.index})")
                return 1
            try:
                for _ in range(10):  # buang frame awal, kamera butuh pemanasan
                    cap.read()
                frame_ok, frame = cap.read()
                if not frame_ok or frame is None:
                    print("webcam        : gagal membaca frame")
                    return 1
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = landmarker.detect(_to_mp_image(rgb))
                print(f"webcam        : OK ({frame.shape[1]}x{frame.shape[0]}) "
                      f"- tangan terdeteksi: {len(res.hand_landmarks)}")
                print("  (kalau 0, coba arahkan telapak tangan ke kamera dengan cahaya cukup)")
            finally:
                cap.release()

    print("=" * 58)
    print(" SIAP" if ok else " ADA MASALAH - lihat pesan di atas")
    return 0 if ok else 1


def _to_mp_image(rgb_array):
    import mediapipe as mp

    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_array)


if __name__ == "__main__":
    raise SystemExit(main())
