# Fixture landmark

File di folder ini dipakai `tests/test_classifier.py` untuk menguji aturan
klasifikasi pada geometri tangan nyata, bukan hanya landmark sintetis.

| File | Asal |
|---|---|
| `fist_landmarks.pbtxt`, `victory_landmarks.pbtxt`, `thumb_up_landmarks.pbtxt`, `thumb_up_rotated_landmarks.pbtxt`, `pointing_up_landmarks.pbtxt`, `pointing_up_rotated_landmarks.pbtxt` | Keluaran uji resmi MediaPipe, lisensi Apache-2.0 — `mediapipe/tasks/testdata/vision` di repo [google-ai-edge/mediapipe](https://github.com/google-ai-edge/mediapipe). |
| `expected_*_hand_landmarks.prototxt` | Sama seperti di atas (gambar uji tangan terbuka, termasuk versi diputar). |
| `loose_fist_landmarks.json` | Hasil inferensi pada foto **“Rock-paper-scissors (rock).png”** dari Wikimedia Commons (CC BY-SA), di-letterbox ke 640×480. Hanya koordinat 21 landmark yang disimpan, bukan gambarnya. Kasus ini penting: rasio kelingking 0.87 (tinggi) tetapi sudut sendi 123°, sehingga hanya lolos sebagai “terlipat” bila sudut ikut dihitung. |

Untuk mencetak rasio dan sudut tiap fixture:

```powershell
.\.venv\Scripts\python.exe tests\analyze_fixtures.py
```
