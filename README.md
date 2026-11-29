# RockPaperScissorsCV

Demo **MediaPipe HandLandmarker** dalam bentuk mini game **gunting–batu–kertas**.
Pemain menunjukkan gesturnya ke webcam, 21 landmark tangan dideteksi, gestur
diklasifikasi, lalu dimainkan melawan AI di browser — best of 3.

Status: **jalan** (fase 1–3 selesai: kamera + deteksi, klasifikasi gestur,
state machine permainan + skor).

![Alur](https://img.shields.io/badge/MediaPipe-HandLandmarker-8b5cf6) ![Python](https://img.shields.io/badge/Python-3.13-3776ab) ![Flask](https://img.shields.io/badge/Flask-3.1-000000)

![Tangkapan layar aplikasi](screenshots/screenshot.png)

*Tampilan utama: video live dengan 21 landmark tangan, panel skor best of 3,
dan panel debug ekstensi jari.*

---

## Kenapa MediaPipe, bukan YOLO

| Aspek | MediaPipe Hands (dipakai) | YOLO + dataset sendiri |
|---|---|---|
| Data latih | **tidak perlu** | perlu kumpulkan & label ratusan gambar |
| Waktu sampai bisa main | jam | hari |
| Output | 21 landmark (x, y, z) per tangan | kotak/kelas, tidak ada struktur jari |
| Kecepatan di CPU | ~15–30 FPS | perlu GPU agar nyaman |
| Kekuatan | geometri jari → aturan gestur mudah | tahan terhadap latar/pose beragam |

Untuk gunting–batu–kertas, yang dibutuhkan adalah **konfigurasi jari**, dan itu
persis yang diberikan landmark. YOLO akan jadi latihan terpisah yang menarik
(lihat roadmap fase 5), tapi bukan titik awal yang efisien.

## Fitur

- **Deteksi live** 21 landmark tangan (hingga 2 tangan), digambar sebagai
  kerangka di atas video, dengan label gestur dan keyakinan per tangan.
- **Pilih kamera input** lewat dropdown di kanan atas: semua webcam terdeteksi,
  bisa diganti saat live (stream lama dimatikan, stream baru langsung jalan),
  dan pilihan terakhir diingat di `localStorage`. Kalau kamera yang tersimpan
  dilepas, aplikasi otomatis kembali ke kamera default.
- **Klasifikasi rule-based** batu/kertas/gunting + `unknown`, tahan terhadap
  ukuran tangan, jarak kamera, dan rotasi tangan.
- **Stabilisasi** gestur lewat voting beberapa frame, jadi label tidak berkedip.
- **Permainan best of 3**: hitung mundur 3-2-1, gestur diambil tepat saat
  hitungan habis, AI memilih acak, skor dan riwayat ronde ditampilkan.
- **Ronde diulang** kalau gestur tidak terbaca (tidak ada poin untuk siapa pun).
- **Panel debug jari**: rasio ekstensi + sudut sendi tiap jari, supaya terlihat
  *kenapa* sebuah gestur dianggap batu/kertas/gunting.
- **Uji gambar diam**: unggah/seret foto tangan untuk melihat landmark dan
  hasil klasifikasinya tanpa webcam.
- **HUD teknis**: FPS, latensi bolak-balik, waktu inferensi, jumlah tangan.

## Menjalankan

```powershell
cd C:\Users\Lenovo\Desktop\MachineVision\RockPaperScissorsCV
.\.venv\Scripts\Activate.ps1
python app.py                 # http://127.0.0.1:5000
```

Lalu buka **http://127.0.0.1:5000**, tekan **Nyalakan kamera**, izinkan akses
kamera, dan tekan **Mulai main**.

Opsi lain:

```powershell
python app.py --port 8000 --open      # port lain + buka browser otomatis
python check_setup.py --camera        # cek environment + webcam
python -m unittest discover -s tests -t . -v   # jalankan test
```

Untuk demo tanpa klik (mis. kiosk atau uji otomatis), buka
`http://127.0.0.1:5000/?autostart=1` (kamera langsung menyala) atau
`...?autostart=1&play=1` (langsung mulai ronde).

### Mulai & berhenti cepat (Windows)

Double-click **`start.bat`** — server dijalankan di background (jendela
tersembunyi), browser terbuka otomatis setelah server siap. Untuk menghentikan,
double-click **`stop.bat`**.

```bat
start.bat            :: port 5000 (default)
start.bat 5001       :: port lain
stop.bat             :: hentikan instance di port 5000
stop.bat 5001        :: hentikan instance di port 5001
```

- Log: `logs\server-<port>.log` (stdout) dan `logs\server-<port>.err.log` (stderr).
- PID: `logs\server-<port>.pid`; dipakai `stop.bat` supaya hanya mematikan
  proses milik aplikasi ini (dicek dari command line `app.py`), bukan proses
  lain yang kebetulan memakai port sama.
- `stop.bat` juga bisa menemukan server yang dijalankan manual dari terminal,
  lewat pemilik port.
- Ingin menjalankan di depan (melihat log langsung)? Pakai `python app.py`.

Membuat environment dari nol (kalau `.venv` dihapus):

```powershell
uv venv .venv --python 3.13
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

> Kamera hanya bisa diakses browser pada **http://127.0.0.1**, **http://localhost**,
> atau HTTPS. Kalau halaman dibuka lewat IP LAN (mis. `http://192.168.1.5:5000`),
> tombol kamera akan gagal — itu batasan keamanan browser, bukan bug aplikasi.

## Arsitektur

```
Browser (webcam)                          Flask (lokal)
┌──────────────────┐   JPEG 640×480   ┌──────────────────────────┐
│ getUserMedia     │ ───────────────► │ decode (OpenCV)          │
│ <canvas> + UI    │                  │ HandLandmarker (VIDEO)   │
│ overlay landmark │ ◄──────────────── │ klasifikasi gestur       │
│ skor & countdown │  landmark+gestur │ stabilisasi + state game │
└──────────────────┘                  └──────────────────────────┘
```

- Inferensi dan aturan permainan ada di **server Python**; browser hanya
  mengambil frame, menggambar, dan menampilkan state.
- Frame dikirim ±15 kali/detik sebagai JPEG (kualitas 72%) lewat `POST /api/frame`.
  Permintaan dikirim berurutan (satu menunggu balasan sebelum kirim berikutnya),
  jadi tidak ada antrean yang menumpuk.
- Satu instance model dipakai bersama semua request dan dilindungi lock.
  Gambar diam memakai instance **IMAGE mode** terpisah supaya tidak terganggu
  tracking video.
- State permainan disimpan di server dan **direset setiap halaman dibuka**.
  Aplikasi ini dirancang untuk satu pemain di satu mesin.

## Cara gestur dikenali

`HandLandmarker` mengembalikan 21 titik: `0` pergelangan, lalu tiap jari 4 titik
(MCP → PIP → DIP → TIP) untuk jempol, telunjuk, tengah, manis, kelingking.

Klasifikasi **rule-based** dan *scale-invariant*. Setiap jari dinilai dengan dua
geometri sekaligus:

1. **Rasio ekstensi**
   `ratio = |MCP→TIP| / (|MCP→PIP| + |PIP→DIP| + |DIP→TIP|)`
   Jari lurus ≈ 0.95–1.00, terlipat ≈ 0.20–0.50.
2. **Sudut sendi PIP** antara `MCP–PIP` dan `TIP–PIP`.
   Jari lurus ≈ 165–180°, terlipat ≈ 5–120°.

Jari dianggap terentang hanya bila **keduanya** lolos ambang (`ratio ≥ 0.78`
dan `sudut ≥ 145°`). Syarat ganda ini penting: pada kepalan yang dilihat dari
samping, rasio bisa naik sampai 0.87 karena tulang saling menutupi, tetapi
sudut sendinya tetap 123° — tanpa sudut, kepalan seperti itu salah dibaca.

Aturan gestur:

| Gestur | Syarat |
|---|---|
| ✊ Batu | telunjuk, tengah, manis, kelingking terlipat |
| ✋ Kertas | keempatnya terentang |
| ✌️ Gunting | telunjuk + tengah terentang, manis + kelingking terlipat |
| 🤔 unknown | pola lain (mis. hanya telunjuk, thumbs up) |

Jempol tidak menentukan gestur, tetapi dipakai untuk menolak **thumbs up**
sebagai batu: kalau jempol terentang dan ujungnya menjulang melewati ruas
telunjuk (≥ 1.2× jarak pergelangan→MCP telunjuk), hasilnya `unknown`.

Ambang dikalibrasi pada landmark asli keluaran MediaPipe yang disimpan di
`tests/data/` (telapak terbuka, kepalan, gunting, thumbs up, menunjuk, dan
kepalan longgar dari foto nyata). Lihat `tests/analyze_fixtures.py` untuk
mencetak rasio/sudut tiap fixture.

## Struktur

```
RockPaperScissorsCV/
├── app.py                     # server Flask + endpoint API
├── start.bat / stop.bat       # jalankan / hentikan server (Windows)
├── check_setup.py             # verifikasi environment + webcam
├── logs/                      # log & PID server (dibuat otomatis)
├── rps/
│   ├── detector.py            # pembungkus HandLandmarker (VIDEO + IMAGE)
│   ├── classifier.py          # rasio + sudut jari → gestur
│   ├── stabilizer.py          # voting antar-frame
│   └── game.py                # state machine best of 3
├── templates/index.html       # halaman demo
├── static/css/style.css
├── static/js/app.js           # kamera, kirim frame, gambar landmark, UI
├── tests/                     # unittest + fixture landmark asli
│   ├── data/                  # .pbtxt/.prototxt/JSON dari repo MediaPipe
│   └── test_*.py
├── models/hand_landmarker.task
└── requirements.txt
```

## API

| Metode & path | Isi |
|---|---|
| `GET /` | halaman demo |
| `GET /api/health` | versi MediaPipe/OpenCV/Python + status model |
| `POST /api/frame` | body JPEG/PNG → landmark, gestur, gestur stabil, state game |
| `POST /api/detect-image` | body JPEG/PNG → landmark + gestur (tanpa state game) |
| `POST /api/game/start` | mulai pertandingan baru |
| `POST /api/game/reset` | kembalikan ke state awal |

Contoh balasan `/api/frame` (dipotong):

```json
{
  "ok": true,
  "hands": [
    {
      "hand": {"label": "Right", "score": 0.99, "scale": 0.34,
               "landmarks": [[0.51, 0.80, 0.0], "... 21 titik ..."]},
      "gesture": {"gesture": "scissors", "label": "Gunting", "confidence": 0.93,
                  "fingers": {"index": {"ratio": 0.99, "angle": 175.2, "extended": true}},
                  "reason": "Telunjuk dan tengah terentang, manis dan kelingking terlipat."}
    }
  ],
  "primary": {"...": "tangan dengan telapak terbesar"},
  "stable": {"gesture": "scissors", "confidence": 0.86, "votes": 7, "total": 9},
  "game": {"phase": "countdown", "round": 1, "player_score": 0, "ai_score": 0,
           "countdown": 3, "phase_ends_at": 1730000000000, "history": []},
  "timing": {"infer_ms": 21.4, "frame_size": [640, 480], "server_time": 1730000000000}
}
```

## Pengujian

36 test tanpa dependensi tambahan (stdlib `unittest`):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

Isi:

- `test_classifier.py` — landmark asli MediaPipe: batu/kertas/gunting/thumbs up/
  menunjuk, invarian rotasi & skala, kepalan longgar dari foto nyata.
- `test_stabilizer.py` — butuh beberapa frame, gestur bolak-balik tidak stabil,
  gestur dipertahankan saat tangan hilang sebentar, reset.
- `test_game.py` — hitung mundur, pengambilan gestur, ronde berikutnya, ronde
  ulang saat gestur tidak terbaca, seri, pertandingan selesai.
- `test_app.py` — halaman, aset statis, health, frame kosong/tanpa tangan,
  start/reset, deteksi gambar.

## Troubleshooting

| Gejala | Sebab & solusi |
|---|---|
| Tombol kamera tidak bereaksi / "Izin kamera ditolak" | Klik ikon kamera di address bar → Allow, muat ulang. Pastikan alamatnya `127.0.0.1`/`localhost`. |
| "Kamera sedang dipakai" | Tutup Zoom/Teams/OBS/tab lain yang memakai kamera. |
| Gestur selalu "Belum terbaca" | Telapak menghadap kamera, cahaya cukup, tangan 40–70 cm, satu tangan saja. |
| Deteksi terasa lambat | Inferensi CPU ~15–30 ms/frame. Tutup aplikasi berat; turunkan `CONFIG.targetFps` di `static/js/app.js`. |
| "Server tidak merespons" | Proses `app.py` berhenti; jalankan lagi lalu tekan Coba lagi. |

## Catatan penting

- **Jangan pakai `.venv` milik proyek lain.** Proyek ini memakai
  `opencv-contrib-python` + `mediapipe`; mencampurnya dengan env yang punya
  `opencv-python`/`torch` akan saling menimpa modul `cv2`.
- `mediapipe` **tidak** dipin ke `numpy` tertentu; env ini memakai `numpy 2.5.5`
  dan berjalan normal. Selesaikan kebutuhan versi di env ini saja.
- `uv venv` tidak memasang `pip`; sudah ditambahkan manual, jadi `python -m pip`
  tetap bisa dipakai.
- `models/hand_landmarker.task` tidak ikut git (7,8 MB) — lihat bagian Model.

## Model

`models/hand_landmarker.task` diunduh dari Google:

```powershell
Invoke-WebRequest `
  -Uri "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task" `
  -OutFile "models\hand_landmarker.task"
```

## Roadmap

| Fase | Isi | Status |
|---|---|---|
| 1 | `app.py` + halaman webcam + `/api/frame` → gesture JSON | ✅ |
| 2 | Klasifikasi gestur (rasio + sudut, stabilisasi) + unit test | ✅ |
| 3 | State machine + skor best-of-3 + countdown + animasi | ✅ |
| 4 | (opsional) kumpulkan data landmark → latih classifier sklearn | — |
| 5 | (opsional) deteksi tangan dengan YOLO sebagai pembanding | — |
