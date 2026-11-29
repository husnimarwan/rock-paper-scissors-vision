"""Skrip kalibrasi: cetak rasio ekstensi & sudut sendi tiap fixture.

Bukan bagian dari test suite; dipakai saat menyetel ambang klasifikasi.
Jalankan: .venv\\Scripts\\python.exe tests\\analyze_fixtures.py
"""

from __future__ import annotations

import json
import re
from math import acos, degrees, dist
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"

FINGERS = {
    "thumb": (1, 2, 3, 4),
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}


def parse(path: Path) -> list[tuple[float, float]]:
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return [(float(point[0]), float(point[1])) for point in data["landmarks"]]

    text = path.read_text(encoding="utf-8")
    xs = [float(value) for value in re.findall(r"x:\s*([-\d.eE+]+)", text)][:21]
    ys = [float(value) for value in re.findall(r"y:\s*([-\d.eE+]+)", text)][:21]
    return list(zip(xs, ys))


def angle_at(a, vertex, c) -> float:
    ax, ay = a[0] - vertex[0], a[1] - vertex[1]
    cx, cy = c[0] - vertex[0], c[1] - vertex[1]
    length = ((ax * ax + ay * ay) ** 0.5) * ((cx * cx + cy * cy) ** 0.5)
    if length < 1e-9:
        return 0.0
    return degrees(acos(max(-1.0, min(1.0, (ax * cx + ay * cy) / length))))


def main() -> None:
    for path in sorted(DATA.glob("*")):
        if path.name.startswith("."):
            continue
        points = parse(path)
        if len(points) != 21:
            print(f"{path.name}: {len(points)} landmark (skip)")
            continue
        print(f"\n{path.name}")
        for name, (mcp, pip, dip, tip) in FINGERS.items():
            chain = dist(points[mcp], points[pip]) + dist(points[pip], points[dip]) + dist(points[dip], points[tip])
            ratio = dist(points[mcp], points[tip]) / chain if chain else 0.0
            print(f"  {name:<7} ratio={ratio:.3f}  angle={angle_at(points[mcp], points[pip], points[tip]):.0f}°")


if __name__ == "__main__":
    main()
