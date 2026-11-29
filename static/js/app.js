/* ==========================================================================
   RockPaperScissorsCV — klien demo MediaPipe HandLandmarker
   Mengirim frame webcam ke server Python, menggambar landmark & gestur,
   dan menampilkan jalannya permainan gunting–batu–kertas.
   ========================================================================== */

(() => {
  "use strict";

  const CONFIG = {
    frameWidth: 640, // lebar frame yang dikirim ke server
    targetFps: 15, // batas atas frame yang diproses
    jpegQuality: 0.72,
    requestTimeout: 6000,
    maxFailures: 6,
  };

  const CAMERA_STORAGE_KEY = "rps.cameraId";

  const GESTURE = {
    rock: { label: "Batu", emoji: "✊", color: "#f59e0b" },
    paper: { label: "Kertas", emoji: "✋", color: "#34d399" },
    scissors: { label: "Gunting", emoji: "✌️", color: "#38bdf8" },
    unknown: { label: "Belum terbaca", emoji: "🤔", color: "#94a3b8" },
  };

  const HAND_CONNECTIONS = [
    [0, 1], [1, 2], [2, 3], [3, 4],
    [0, 5], [5, 6], [6, 7], [7, 8],
    [5, 9], [9, 10], [10, 11], [11, 12],
    [9, 13], [13, 14], [14, 15], [15, 16],
    [13, 17], [17, 18], [18, 19], [19, 20],
    [0, 17],
  ];
  const PALM = [0, 5, 9, 13, 17];
  const FINGERTIPS = new Set([4, 8, 12, 16, 20]);
  const FINGER_ORDER = ["thumb", "index", "middle", "ring", "pinky"];
  const RING_CIRCUMFERENCE = 2 * Math.PI * 54;

  const PHASE_TEXT = {
    idle: "Siap",
    countdown: "Hitung mundur",
    reveal: "Hasil ronde",
    match_over: "Selesai",
  };

  const els = {
    video: document.getElementById("video"),
    overlay: document.getElementById("overlay"),
    stage: document.getElementById("stage"),
    stageBadge: document.getElementById("stage-badge"),
    stageBadgeText: document.getElementById("stage-badge-text"),
    cameraPill: document.getElementById("camera-pill"),
    cameraPillText: document.getElementById("camera-pill-text"),
    cameraSelect: document.getElementById("camera-select"),
    cameraPicker: document.getElementById("camera-picker"),
    fpsPill: document.getElementById("fps-pill"),
    latencyPill: document.getElementById("latency-pill"),

    cameraOff: document.getElementById("camera-off"),
    cameraOffTitle: document.getElementById("camera-off-title"),
    cameraOffText: document.getElementById("camera-off-text"),
    cameraOffNote: document.getElementById("camera-off-note"),
    btnEnable: document.getElementById("btn-enable"),

    toggleMirror: document.getElementById("toggle-mirror"),
    toggleLandmarks: document.getElementById("toggle-landmarks"),

    countdown: document.getElementById("countdown"),
    countdownNumber: document.getElementById("countdown-number"),
    ringProgress: document.getElementById("ring-progress"),

    revealFlash: document.getElementById("reveal-flash"),
    revealEmoji: document.getElementById("reveal-emoji"),
    revealTitle: document.getElementById("reveal-title"),
    noHand: document.getElementById("no-hand"),

    gestureTile: document.getElementById("gesture-tile"),
    gestureLabel: document.getElementById("gesture-label"),
    gestureStability: document.getElementById("gesture-stability"),
    gestureMeter: document.getElementById("gesture-meter"),
    gestureReason: document.getElementById("gesture-reason"),
    fingers: document.getElementById("fingers"),

    roundLabel: document.getElementById("round-label"),
    phasePill: document.getElementById("phase-pill"),
    playerScore: document.getElementById("player-score"),
    aiScore: document.getElementById("ai-score"),
    playerDots: document.getElementById("player-dots"),
    aiDots: document.getElementById("ai-dots"),
    message: document.getElementById("message"),

    duelPlayer: document.getElementById("duel-player"),
    duelAi: document.getElementById("duel-ai"),
    duelPlayerEmoji: document.getElementById("duel-player-emoji"),
    duelPlayerLabel: document.getElementById("duel-player-label"),
    duelAiEmoji: document.getElementById("duel-ai-emoji"),
    duelAiLabel: document.getElementById("duel-ai-label"),

    btnStart: document.getElementById("btn-start"),
    btnReset: document.getElementById("btn-reset"),
    history: document.getElementById("history"),

    techModel: document.getElementById("tech-model"),
    techHands: document.getElementById("tech-hands"),
    techInfer: document.getElementById("tech-infer"),
    techRuntime: document.getElementById("tech-runtime"),
    footNote: document.getElementById("foot-note"),

    btnImageModal: document.getElementById("btn-image-modal"),
    modal: document.getElementById("modal-image"),
    btnCloseModal: document.getElementById("btn-close-modal"),
    dropzone: document.getElementById("dropzone"),
    fileInput: document.getElementById("file-input"),
    previewWrap: document.getElementById("preview-wrap"),
    previewCanvas: document.getElementById("preview-canvas"),
    previewResult: document.getElementById("preview-result"),
  };

  const state = {
    stream: null,
    running: false,
    sending: false,
    mirror: true,
    showLandmarks: true,
    cameraId: readStoredCameraId(),
    cameraDevices: [],
    game: null,
    phase: "idle",
    lastPhase: "idle",
    clockOffset: 0,
    hands: [],
    failures: 0,
    lastCountdownNumber: null,
    countdownTotal: 3,
    fps: { count: 0, since: performance.now() },
    revealTimer: null,
    starting: false,
    previewUrl: null,
  };

  /* ------------------------------------------------------------------ utils */

  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

  function hexToRgba(hex, alpha) {
    const value = hex.replace("#", "");
    const r = parseInt(value.slice(0, 2), 16);
    const g = parseInt(value.slice(2, 4), 16);
    const b = parseInt(value.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function setText(el, text) {
    if (el && el.textContent !== text) el.textContent = text;
  }

  function setPill(pill, stateName, text) {
    pill.dataset.state = stateName;
    const label = pill.querySelector("span");
    if (label) setText(label, text);
  }

  /* --------------------------------------------------------------- kamera */

  function readStoredCameraId() {
    try {
      return window.localStorage.getItem(CAMERA_STORAGE_KEY) || "";
    } catch (error) {
      return "";
    }
  }

  function storeCameraId(deviceId) {
    try {
      if (deviceId) window.localStorage.setItem(CAMERA_STORAGE_KEY, deviceId);
      else window.localStorage.removeItem(CAMERA_STORAGE_KEY);
    } catch (error) {
      /* localStorage bisa diblokir; pilihan tetap berlaku untuk sesi ini. */
    }
  }

  function activeCameraId() {
    const track = state.stream ? state.stream.getVideoTracks()[0] : null;
    const settings = track && track.getSettings ? track.getSettings() : {};
    return settings.deviceId || "";
  }

  /** Isi dropdown dengan kamera yang tersedia (label terbaca setelah izin). */
  async function refreshCameras() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;

    let devices = [];
    try {
      devices = await navigator.mediaDevices.enumerateDevices();
    } catch (error) {
      return;
    }

    const cameras = devices.filter((device) => device.kind === "videoinput" && device.deviceId);
    state.cameraDevices = cameras;

    const select = els.cameraSelect;
    const selected = state.cameraId || "";
    select.innerHTML = "";
    select.add(new Option("Kamera default", ""));

    cameras.forEach((camera, index) => {
      select.add(new Option(camera.label || `Kamera ${index + 1}`, camera.deviceId));
    });

    // Kamera tersimpan yang sedang tidak terpasang tetap ditampilkan.
    if (selected && !cameras.some((camera) => camera.deviceId === selected)) {
      select.add(new Option("Kamera tersimpan (offline)", selected));
    }

    select.value = selected;
    select.disabled = cameras.length === 0 && !selected;
    els.cameraPicker.title = cameras.length
      ? `${cameras.length} kamera terdeteksi — pilih kamera input`
      : "Belum ada kamera terdeteksi — izinkan akses kamera dulu";
  }

  function showCameraOff(title, text, note, isError = false) {
    els.cameraOff.hidden = false;
    els.cameraOff.dataset.error = isError ? "true" : "false";
    setText(els.cameraOffTitle, title);
    setText(els.cameraOffText, text);
    setText(els.cameraOffNote, note || "");
    els.cameraOffNote.hidden = !note;
    els.btnEnable.textContent = isError ? "Coba lagi" : "Nyalakan kamera";
  }

  function hideCameraOff() {
    els.cameraOff.hidden = true;
  }

  function cameraErrorMessage(error) {
    const name = error && error.name ? error.name : "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError" || name === "SecurityError") {
      return {
        title: "Izin kamera ditolak",
        text: "Klik ikon kamera di address bar, pilih “Allow”, lalu muat ulang halaman ini.",
        note: "Browser hanya mengizinkan kamera pada http://127.0.0.1, http://localhost, atau HTTPS.",
      };
    }
    if (name === "NotFoundError" || name === "DevicesNotFoundError" || name === "OverconstrainedError") {
      return {
        title: "Kamera tidak ditemukan",
        text: "Tidak ada webcam yang bisa dipakai. Sambungkan kamera lalu coba lagi.",
        note: "Kalau kamera ada tetapi tidak terdeteksi, tutup aplikasi lain yang memakainya.",
      };
    }
    if (name === "NotReadableError" || name === "TrackStartError") {
      return {
        title: "Kamera sedang dipakai",
        text: "Aplikasi lain (Zoom, Teams, OBS, tab lain) sedang memakai kamera ini.",
        note: "Tutup aplikasi tersebut lalu tekan Coba lagi.",
      };
    }
    return {
      title: "Kamera gagal dinyalakan",
      text: (error && error.message) || "Terjadi kesalahan yang tidak dikenal.",
      note: "Coba muat ulang halaman atau gunakan browser Chromium terbaru.",
    };
  }

  async function startStream() {
    const video = {
      width: { ideal: 640 },
      height: { ideal: 480 },
      frameRate: { ideal: 30, max: 30 },
    };
    if (state.cameraId) video.deviceId = { exact: state.cameraId };
    else video.facingMode = "user";

    const stream = await navigator.mediaDevices.getUserMedia({ audio: false, video });

    state.stream = stream;
    els.video.srcObject = stream;
    await els.video.play();
    els.video.classList.toggle("mirror", state.mirror);

    const track = stream.getVideoTracks()[0];
    if (track) {
      track.addEventListener("ended", onTrackEnded);
      const deviceId = activeCameraId();
      if (deviceId) {
        state.cameraId = deviceId;
        storeCameraId(deviceId);
      }
    }

    state.running = true;
    state.failures = 0;
    state.fps.count = 0;
    state.fps.since = performance.now();
    hideCameraOff();
    setPill(els.cameraPill, "on", "Kamera aktif");
    els.stageBadge.dataset.state = "on";
    const width = els.video.videoWidth || 640;
    const height = els.video.videoHeight || 480;
    setText(els.stageBadgeText, `LIVE · ${width}×${height}`);
    els.footNote.textContent = "kamera aktif";

    sizeOverlay();
    scheduleFrame();
    renderGame(state.game);
    await refreshCameras();
  }

  function onTrackEnded() {
    if (!state.stream) return;
    state.stream = null;
    state.running = false;
    els.video.srcObject = null;
    clearOverlay();
    setPill(els.cameraPill, "off", "Kamera terputus");
    els.stageBadge.dataset.state = "error";
    setText(els.stageBadgeText, "KAMERA TERPUTUS");
    showCameraOff(
      "Kamera terputus",
      "Perangkat kamera dilepas atau dihentikan aplikasi lain.",
      "Pilih kamera lain di daftar, lalu tekan Coba lagi.",
      true
    );
    refreshCameras();
  }

  function stopStream() {
    const stream = state.stream;
    state.stream = null;
    state.running = false;
    state.sending = false;
    if (stream) stream.getTracks().forEach((track) => track.stop());
    els.video.srcObject = null;
    clearOverlay();
  }

  function showCameraFailure(error) {
    const info = cameraErrorMessage(error);
    showCameraOff(info.title, info.text, info.note, true);
    setPill(els.cameraPill, "off", "Kamera mati");
    els.stageBadge.dataset.state = "error";
    setText(els.stageBadgeText, "KAMERA GAGAL");
  }

  async function enableCamera() {
    if (state.stream) return true;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showCameraOff(
        "Browser tidak mendukung kamera",
        "API getUserMedia tidak tersedia di halaman ini.",
        "Buka lewat http://127.0.0.1:5000 (bukan file://) dengan Chrome, Edge, atau Firefox terbaru.",
        true
      );
      return false;
    }

    setPill(els.cameraPill, "connecting", "Menghubungkan…");
    els.btnEnable.disabled = true;
    els.cameraSelect.disabled = true;

    try {
      await startStream();
      return true;
    } catch (error) {
      stopStream();

      // Kamera yang tersimpan sudah tidak tersedia → coba kamera default.
      const unavailable = error && (error.name === "OverconstrainedError" || error.name === "NotFoundError");
      if (state.cameraId && unavailable) {
        state.cameraId = "";
        storeCameraId("");
        try {
          await startStream();
          return true;
        } catch (retryError) {
          showCameraFailure(retryError);
          return false;
        }
      }

      showCameraFailure(error);
      return false;
    } finally {
      els.btnEnable.disabled = false;
      refreshCameras();
    }
  }

  async function selectCamera(deviceId) {
    state.cameraId = deviceId;
    storeCameraId(deviceId);

    if (!state.running) {
      els.footNote.textContent = deviceId ? "kamera dipilih" : "kamera default dipilih";
      return;
    }

    stopStream();
    setPill(els.cameraPill, "connecting", "Mengganti kamera…");
    const ok = await enableCamera();
    if (ok) els.footNote.textContent = "kamera diganti";
  }

  function sizeOverlay() {
    const width = els.video.videoWidth || 640;
    const height = els.video.videoHeight || 480;
    if (els.overlay.width !== width || els.overlay.height !== height) {
      els.overlay.width = width;
      els.overlay.height = height;
    }
    drawOverlay();
  }

  function clearOverlay() {
    const ctx = els.overlay.getContext("2d");
    ctx.clearRect(0, 0, els.overlay.width, els.overlay.height);
  }

  /* ----------------------------------------------------------- frame loop */

  const grabCanvas = document.createElement("canvas");
  const grabCtx = grabCanvas.getContext("2d");

  function captureFrame() {
    const video = els.video;
    if (!video.videoWidth || !video.videoHeight) return Promise.resolve(null);

    const width = CONFIG.frameWidth;
    const height = Math.round((width * video.videoHeight) / video.videoWidth);
    if (grabCanvas.width !== width || grabCanvas.height !== height) {
      grabCanvas.width = width;
      grabCanvas.height = height;
    }
    grabCtx.drawImage(video, 0, 0, width, height);

    return new Promise((resolve) => {
      grabCanvas.toBlob((blob) => resolve(blob), "image/jpeg", CONFIG.jpegQuality);
    });
  }

  let frameTimer = null;

  function scheduleFrame(delay = 0) {
    clearTimeout(frameTimer);
    if (!state.running) return;
    frameTimer = setTimeout(processFrame, delay);
  }

  async function processFrame() {
    if (!state.running) return;
    if (document.hidden) {
      scheduleFrame(250);
      return;
    }

    const started = performance.now();
    if (!state.sending) {
      state.sending = true;
      try {
        const blob = await captureFrame();
        if (!blob) {
          // Video belum siap (mis. baru dinyalakan) — coba lagi sebentar.
          scheduleFrame(120);
          return;
        }
        await sendFrame(blob, started);
      } catch (error) {
        handleFrameError(error);
      } finally {
        state.sending = false;
      }
    }

    const elapsed = performance.now() - started;
    scheduleFrame(Math.max(0, 1000 / CONFIG.targetFps - elapsed));
  }

  async function sendFrame(blob, started) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), CONFIG.requestTimeout);
    let response;
    try {
      response = await fetch("/api/frame", {
        method: "POST",
        headers: { "Content-Type": "image/jpeg" },
        body: blob,
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timer);
    }

    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.error || `HTTP ${response.status}`);
    }
    handleFrame(await response.json(), performance.now() - started);
  }

  function handleFrame(data, roundTripMs) {
    if (!data || !data.ok) {
      handleFrameError(new Error((data && data.error) || "Server mengembalikan respons tidak valid."));
      return;
    }

    state.failures = 0;
    state.clockOffset = data.timing.server_time - Date.now();
    state.hands = data.hands || [];

    const now = performance.now();
    state.fps.count += 1;
    const fpsWindow = now - state.fps.since;
    if (fpsWindow >= 1000) {
      state.fps.fps = Math.round((state.fps.count * 1000) / fpsWindow);
      state.fps.count = 0;
      state.fps.since = now;
      setText(els.fpsPill, `${state.fps.fps} FPS`);
    }
    setText(els.latencyPill, `${Math.round(roundTripMs)} ms`);
    els.latencyPill.title = `Bolak-balik ${Math.round(roundTripMs)} ms · inferensi server ${data.timing.infer_ms} ms`;
    setText(els.techInfer, `${data.timing.infer_ms} ms`);

    const handCount = state.hands.length;
    setText(els.techHands, handCount === 0 ? "tidak ada" : `${handCount} tangan`);
    setText(els.footNote, `${data.timing.frame_size[0]}×${data.timing.frame_size[1]} · q${Math.round(CONFIG.jpegQuality * 100)}`);

    drawOverlay();
    renderDetection(data.primary, data.stable);
    renderGame(data.game);
  }

  function handleFrameError(error) {
    state.failures += 1;
    if (error && error.name === "AbortError") {
      setText(els.footNote, "timeout, mencoba lagi…");
      return;
    }
    setText(els.footNote, "gagal mengirim frame, mencoba lagi…");
    if (state.failures >= CONFIG.maxFailures) {
      state.running = false;
      state.stream?.getTracks().forEach((track) => track.stop());
      state.stream = null;
      els.video.srcObject = null;
      setPill(els.cameraPill, "off", "Kamera mati");
      els.stageBadge.dataset.state = "error";
      setText(els.stageBadgeText, "KONEKSI PUTUS");
      showCameraOff(
        "Server tidak merespons",
        "Pastikan app.py masih berjalan di terminal, lalu tekan Coba lagi.",
        "Kesalahan: " + ((error && error.message) || "tidak diketahui"),
        true
      );
    }
  }

  /* --------------------------------------------------------------- overlay */

  function drawOverlay() {
    const ctx = els.overlay.getContext("2d");
    ctx.clearRect(0, 0, els.overlay.width, els.overlay.height);
    if (!state.showLandmarks || !state.hands.length) return;

    const width = els.overlay.width;
    const height = els.overlay.height;
    for (const item of state.hands) {
      drawHand(ctx, item, width, height, state.mirror, true);
    }
  }

  function drawHand(ctx, item, width, height, mirror, withLabel) {
    const landmarks = item.hand.landmarks;
    const meta = GESTURE[item.gesture.gesture] || GESTURE.unknown;
    const x = (index) => (mirror ? 1 - landmarks[index][0] : landmarks[index][0]) * width;
    const y = (index) => landmarks[index][1] * height;

    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.shadowColor = meta.color;
    ctx.shadowBlur = width * 0.014;

    // Telapak sebagai bidang tipis supaya bentuk tangan lebih mudah dibaca.
    ctx.beginPath();
    ctx.moveTo(x(PALM[0]), y(PALM[0]));
    for (let i = 1; i < PALM.length; i += 1) ctx.lineTo(x(PALM[i]), y(PALM[i]));
    ctx.closePath();
    ctx.fillStyle = hexToRgba(meta.color, 0.1);
    ctx.fill();

    ctx.strokeStyle = hexToRgba(meta.color, 0.8);
    ctx.lineWidth = Math.max(2, width * 0.0045);
    for (const [a, b] of HAND_CONNECTIONS) {
      ctx.beginPath();
      ctx.moveTo(x(a), y(a));
      ctx.lineTo(x(b), y(b));
      ctx.stroke();
    }

    for (let i = 0; i < 21; i += 1) {
      const isTip = FINGERTIPS.has(i);
      ctx.beginPath();
      ctx.arc(x(i), y(i), isTip ? width * 0.0078 : width * 0.0052, 0, Math.PI * 2);
      ctx.fillStyle = isTip ? "#f8fafc" : meta.color;
      ctx.fill();
      if (isTip) {
        ctx.lineWidth = Math.max(1, width * 0.002);
        ctx.strokeStyle = meta.color;
        ctx.stroke();
      }
    }
    ctx.restore();

    if (!withLabel) return;
    const label = `${meta.emoji} ${meta.label} · ${Math.round(item.gesture.confidence * 100)}%`;
    const fontSize = Math.max(11, width * 0.021);
    ctx.save();
    ctx.font = `600 ${fontSize}px "Segoe UI", system-ui, sans-serif`;
    const textWidth = ctx.measureText(label).width;
    const padX = fontSize * 0.6;
    const boxW = textWidth + padX * 2;
    const boxH = fontSize * 1.9;
    let boxX = x(0) - boxW / 2;
    let boxY = y(0) + fontSize * 0.9;
    boxX = clamp(boxX, 4, width - boxW - 4);
    boxY = clamp(boxY, 4, height - boxH - 4);

    ctx.fillStyle = "rgba(5, 9, 18, 0.72)";
    ctx.strokeStyle = hexToRgba(meta.color, 0.45);
    ctx.lineWidth = 1;
    roundRect(ctx, boxX, boxY, boxW, boxH, boxH / 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = "#f1f5f9";
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.fillText(label, boxX + padX, boxY + boxH / 2 + 0.5);
    ctx.restore();
  }

  function roundRect(ctx, x, y, width, height, radius) {
    const r = Math.min(radius, height / 2, width / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + width, y, x + width, y + height, r);
    ctx.arcTo(x + width, y + height, x, y + height, r);
    ctx.arcTo(x, y + height, x, y, r);
    ctx.arcTo(x, y, x + width, y, r);
    ctx.closePath();
  }

  /* ------------------------------------------------------------- deteksi UI */

  function renderDetection(primary, stable) {
    const gestureKey = primary ? primary.gesture.gesture : "unknown";
    const meta = GESTURE[gestureKey] || GESTURE.unknown;

    els.gestureTile.dataset.gesture = gestureKey;
    els.gestureTile.textContent = meta.emoji;
    setText(els.gestureLabel, meta.label);

    const stableKey = stable ? stable.gesture : "unknown";
    const isStable = stableKey !== "unknown" && stableKey === gestureKey;
    let stabilityText = "—";
    if (isStable) stabilityText = "stabil";
    else if (primary && gestureKey === "unknown") stabilityText = "bukan gestur";
    else if (primary) stabilityText = "menunggu";
    els.gestureStability.dataset.state = isStable ? "stable" : "wait";
    setText(els.gestureStability, stabilityText);

    const confidence = primary ? primary.gesture.confidence : 0;
    els.gestureMeter.style.width = `${Math.round(confidence * 100)}%`;

    if (!primary) {
      setText(els.gestureReason, "Arahkan telapak tangan ke kamera dengan cahaya cukup.");
    } else {
      setText(els.gestureReason, primary.gesture.reason);
    }

    for (const name of FINGER_ORDER) {
      const row = els.fingers.querySelector(`[data-finger="${name}"]`);
      if (!row) continue;
      const finger = primary ? primary.gesture.fingers[name] : null;
      const bar = row.querySelector("i");
      bar.style.width = `${finger ? Math.round(finger.extension * 100) : 0}%`;
      row.dataset.extended = finger && finger.extended ? "true" : "false";
    }

    els.noHand.hidden = state.hands.length > 0 || !state.running;
  }

  /* --------------------------------------------------------------- game UI */

  function renderGame(game) {
    if (!game) {
      els.btnStart.disabled = false;
      return;
    }

    state.game = game;
    state.countdownTotal = game.countdown_s || 3;
    state.phase = game.phase;

    setText(els.roundLabel, `Ronde ${game.round} · best of ${game.wins_needed * 2 - 1}`);
    setText(els.phasePill, PHASE_TEXT[game.phase] || game.phase);
    els.phasePill.dataset.phase = game.phase;

    setText(els.playerScore, String(game.player_score));
    setText(els.aiScore, String(game.ai_score));
    renderDots(els.playerDots, game.player_score, game.wins_needed, "player");
    renderDots(els.aiDots, game.ai_score, game.wins_needed, "ai");

    setText(els.message, game.message);
    els.message.dataset.result = game.result || "";

    // Kartu duel hanya terisi saat hasil ronde sudah diketahui.
    const revealed = game.phase === "reveal" || game.phase === "match_over";
    if (revealed && game.player_gesture) {
      const playerMeta = GESTURE[game.player_gesture];
      const aiMeta = GESTURE[game.ai_gesture];
      setText(els.duelPlayerEmoji, playerMeta.emoji);
      setText(els.duelPlayerLabel, playerMeta.label);
      setText(els.duelAiEmoji, aiMeta.emoji);
      setText(els.duelAiLabel, aiMeta.label);
      els.duelPlayer.dataset.empty = "false";
      els.duelAi.dataset.empty = "false";
      els.duelPlayer.dataset.result = game.result === "win" ? "win" : game.result === "lose" ? "lose" : "";
      els.duelAi.dataset.result = game.result === "lose" ? "win" : game.result === "win" ? "lose" : "";
    } else if (game.phase === "idle" || game.phase === "countdown") {
      els.duelPlayer.dataset.empty = "true";
      els.duelAi.dataset.empty = "true";
      els.duelPlayer.dataset.result = "";
      els.duelAi.dataset.result = "";
      setText(els.duelPlayerEmoji, "❔");
      setText(els.duelPlayerLabel, "—");
      setText(els.duelAiEmoji, "🤖");
      setText(els.duelAiLabel, "—");
    } else if (game.phase === "reveal" && game.result === "retry") {
      els.duelPlayer.dataset.empty = "true";
      els.duelAi.dataset.empty = "true";
      els.duelPlayer.dataset.result = "";
      els.duelAi.dataset.result = "";
      setText(els.duelPlayerEmoji, "❔");
      setText(els.duelPlayerLabel, "—");
      setText(els.duelAiEmoji, "🤖");
      setText(els.duelAiLabel, "—");
    }

    renderHistory(game.history);

    const canStart = game.phase === "idle" || game.phase === "match_over";
    els.btnStart.disabled = !canStart || state.starting;
    els.btnStart.textContent = game.match_over ? "Main lagi" : "Mulai main";

    if (game.phase === "countdown") {
      els.countdown.hidden = false;
    } else {
      els.countdown.hidden = true;
    }

    if (game.phase !== "reveal" && game.phase !== "match_over") {
      hideReveal();
    }
  }

  function renderDots(container, score, winsNeeded, who) {
    const wanted = winsNeeded;
    if (container.children.length !== wanted) {
      container.innerHTML = "";
      for (let i = 0; i < wanted; i += 1) container.appendChild(document.createElement("i"));
    }
    Array.from(container.children).forEach((dot, index) => {
      dot.classList.toggle("filled", index < score);
    });
    container.title = `${score} dari ${wanted} kemenangan`;
    container.dataset.who = who;
  }

  function renderHistory(history) {
    const items = history || [];
    const signature = items.map((item) => `${item.round}${item.result}`).join("|");
    if (els.history.dataset.signature === signature) return;
    els.history.dataset.signature = signature;
    els.history.innerHTML = "";
    for (const item of items) {
      const li = document.createElement("li");
      li.dataset.result = item.result;
      const icon = item.result === "win" ? "✓" : item.result === "lose" ? "✗" : "=";
      li.textContent = `R${item.round} ${icon}`;
      li.title = `Ronde ${item.round}: kamu ${GESTURE[item.player]?.label || "?"} vs AI ${GESTURE[item.ai]?.label || "?"} — ${item.result}`;
      els.history.appendChild(li);
    }
  }

  /* ------------------------------------------------------------- countdown */

  function tick() {
    const game = state.game;
    if (game && game.phase === "countdown" && game.phase_ends_at) {
      const now = Date.now() + state.clockOffset;
      const remaining = Math.max(0, (game.phase_ends_at - now) / 1000);
      const total = state.countdownTotal || 3;
      const progress = clamp(remaining / total, 0, 1);
      els.ringProgress.style.strokeDashoffset = String(RING_CIRCUMFERENCE * (1 - progress));

      const number = Math.max(1, Math.ceil(remaining - 0.001));
      if (number !== state.lastCountdownNumber) {
        state.lastCountdownNumber = number;
        els.countdownNumber.textContent = String(number);
        els.countdownNumber.classList.remove("pop");
        void els.countdownNumber.offsetWidth;
        els.countdownNumber.classList.add("pop");
      }
    } else {
      state.lastCountdownNumber = null;
    }

    if (state.phase !== state.lastPhase) {
      if (state.phase === "reveal" && state.game) showReveal(state.game);
      if (state.phase !== "reveal") hideReveal();
      state.lastPhase = state.phase;
    }

    requestAnimationFrame(tick);
  }

  function showReveal(game) {
    const result = game.result || "draw";
    const map = {
      win: { emoji: "🎉", title: "Kamu menang!" },
      lose: { emoji: "🤖", title: "AI menang" },
      draw: { emoji: "🤝", title: "Seri!" },
      retry: { emoji: "🙈", title: "Gestur belum terbaca" },
    };
    const info = map[result] || map.draw;
    els.revealEmoji.textContent = info.emoji;
    els.revealTitle.textContent = info.title;
    els.revealFlash.dataset.result = result;
    els.revealFlash.hidden = false;
    clearTimeout(state.revealTimer);
    state.revealTimer = setTimeout(hideReveal, result === "retry" ? 1300 : 1700);
  }

  function hideReveal() {
    clearTimeout(state.revealTimer);
    els.revealFlash.hidden = true;
  }

  /* ----------------------------------------------------------------- aksi */

  async function startGame() {
    if (state.starting) return;
    state.starting = true;
    els.btnStart.disabled = true;
    try {
      if (!state.running) {
        const ok = await enableCamera();
        if (!ok) return;
      }
      const data = await postJson("/api/game/start");
      renderGame(data.game);
      els.footNote.textContent = "ronde dimulai";
    } catch (error) {
      els.footNote.textContent = "gagal memulai permainan";
      showCameraOff(
        "Tidak bisa memulai permainan",
        "Permintaan ke server gagal. Pastikan app.py berjalan lalu coba lagi.",
        String(error && error.message ? error.message : error),
        true
      );
    } finally {
      state.starting = false;
      renderGame(state.game);
    }
  }

  async function resetGame(silent = false) {
    try {
      const data = await postJson("/api/game/reset");
      renderGame(data.game);
      hideReveal();
      if (!silent) els.footNote.textContent = "skor direset";
    } catch (error) {
      if (!silent) els.footNote.textContent = "gagal reset";
    }
  }

  async function postJson(path) {
    const response = await fetch(path, { method: "POST" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }

  /* ---------------------------------------------------------- modal gambar */

  function openModal() {
    els.modal.hidden = false;
    els.dropzone.focus();
  }

  function closeModal() {
    els.modal.hidden = true;
  }

  function pickFile() {
    els.fileInput.click();
  }

  async function handleFile(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      els.previewResult.innerHTML = '<p class="preview-error">File harus berupa gambar (JPG/PNG).</p>';
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      els.previewResult.innerHTML = '<p class="preview-error">Ukuran gambar maksimal 8 MB.</p>';
      return;
    }

    if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
    state.previewUrl = URL.createObjectURL(file);
    const image = new Image();
    image.src = state.previewUrl;

    try {
      await image.decode();
    } catch (error) {
      els.previewResult.innerHTML = '<p class="preview-error">Gambar tidak bisa dibaca.</p>';
      return;
    }

    // Gambar besar dikecilkan supaya kanvas tetap ringan.
    const maxSide = 960;
    const scale = Math.min(1, maxSide / Math.max(image.naturalWidth, image.naturalHeight));
    const width = Math.round(image.naturalWidth * scale);
    const height = Math.round(image.naturalHeight * scale);

    els.previewWrap.hidden = false;
    els.previewCanvas.width = width;
    els.previewCanvas.height = height;
    const ctx = els.previewCanvas.getContext("2d");
    ctx.drawImage(image, 0, 0, width, height);
    els.previewResult.innerHTML = '<p class="preview-empty">Menjalankan HandLandmarker…</p>';
    els.dropzone.classList.add("compact");
    const dropzoneTitle = els.dropzone.querySelector("strong");
    if (dropzoneTitle) dropzoneTitle.textContent = "Ganti gambar";

    try {
      const blob = await new Promise((resolve) => els.previewCanvas.toBlob(resolve, "image/jpeg", 0.9));
      const response = await fetch("/api/detect-image", {
        method: "POST",
        headers: { "Content-Type": "image/jpeg" },
        body: blob,
      });
      const data = await response.json();
      if (!data.ok) throw new Error(data.error || "deteksi gagal");

      const hands = data.hands || [];
      for (const item of hands) drawHand(ctx, item, width, height, false, true);
      renderPreviewResult(hands, data.timing.infer_ms);
    } catch (error) {
      els.previewResult.innerHTML = `<p class="preview-error">Gagal memproses gambar: ${escapeHtml(String(error.message || error))}</p>`;
    }
  }

  function renderPreviewResult(hands, inferMs) {
    if (!hands.length) {
      els.previewResult.innerHTML =
        `<p class="preview-empty">Tidak ada tangan terdeteksi. Coba foto dengan tangan lebih besar, jelas, dan menghadap kamera.</p>` +
        `<p class="preview-empty">Inferensi ${inferMs} ms.</p>`;
      return;
    }

    const rows = hands
      .map((item) => {
        const meta = GESTURE[item.gesture.gesture] || GESTURE.unknown;
        const handed = item.hand.label === "Left" ? "kiri" : item.hand.label === "Right" ? "kanan" : "?";
        return `<div class="preview-hand">
          <span class="preview-emoji">${meta.emoji}</span>
          <div>
            <strong>${meta.label} · ${Math.round(item.gesture.confidence * 100)}%</strong><br>
            <small>Tangan ${handed} · ${item.gesture.reason}</small>
          </div>
        </div>`;
      })
      .join("");

    els.previewResult.innerHTML = rows + `<p class="preview-empty">Inferensi ${inferMs} ms.</p>`;
  }

  function escapeHtml(text) {
    return text.replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }

  /* ---------------------------------------------------------------- health */

  async function loadHealth() {
    try {
      const response = await fetch("/api/health");
      const data = await response.json();
      if (data.model) setText(els.techModel, data.model.replace(".task", ""));
      setText(
        els.techRuntime,
        `MediaPipe ${data.mediapipe} · Python ${data.python}`
      );
    } catch (error) {
      setText(els.techRuntime, "server tidak terjangkau");
    }
  }

  /* ------------------------------------------------------------------ init */

  function bindEvents() {
    els.btnEnable.addEventListener("click", enableCamera);
    els.btnStart.addEventListener("click", startGame);
    els.btnReset.addEventListener("click", resetGame);

    els.cameraSelect.addEventListener("change", async () => {
      els.cameraSelect.disabled = true;
      try {
        await selectCamera(els.cameraSelect.value);
      } finally {
        await refreshCameras();
      }
    });

    if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
      // Kamera USB dicolok/dilepas → perbarui daftar.
      navigator.mediaDevices.addEventListener("devicechange", refreshCameras);
    }

    els.toggleMirror.addEventListener("change", () => {
      state.mirror = els.toggleMirror.checked;
      els.video.classList.toggle("mirror", state.mirror);
      drawOverlay();
    });

    els.toggleLandmarks.addEventListener("change", () => {
      state.showLandmarks = els.toggleLandmarks.checked;
      drawOverlay();
    });

    els.video.addEventListener("loadedmetadata", sizeOverlay);
    els.video.addEventListener("resize", sizeOverlay);

    els.btnImageModal.addEventListener("click", openModal);
    els.btnCloseModal.addEventListener("click", closeModal);
    els.modal.addEventListener("click", (event) => {
      if (event.target === els.modal) closeModal();
    });
    els.dropzone.addEventListener("click", pickFile);
    els.dropzone.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        pickFile();
      }
    });
    els.fileInput.addEventListener("change", () => {
      handleFile(els.fileInput.files[0]);
      els.fileInput.value = "";
    });
    els.dropzone.addEventListener("dragover", (event) => {
      event.preventDefault();
      els.dropzone.classList.add("dragover");
    });
    els.dropzone.addEventListener("dragleave", () => els.dropzone.classList.remove("dragover"));
    els.dropzone.addEventListener("drop", (event) => {
      event.preventDefault();
      els.dropzone.classList.remove("dragover");
      handleFile(event.dataTransfer.files[0]);
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !els.modal.hidden) closeModal();
    });

    window.addEventListener("beforeunload", () => {
      state.running = false;
      state.stream?.getTracks().forEach((track) => track.stop());
    });
  }

  function init() {
    bindEvents();
    loadHealth();
    refreshCameras();
    renderGame({
      phase: "idle",
      round: 1,
      player_score: 0,
      ai_score: 0,
      wins_needed: 2,
      countdown_s: 3,
      phase_ends_at: null,
      player_gesture: null,
      ai_gesture: null,
      result: null,
      message: "Tekan “Mulai main” lalu tunjukkan gesturmu saat hitungan habis.",
      match_over: false,
      history: [],
    });
    requestAnimationFrame(tick);

    // Server menyimpan state permainan; mulai dari bersih setiap halaman dibuka.
    resetGame(true);

    // ?autostart=1 menyalakan kamera otomatis; &play=1 langsung memulai ronde.
    const params = new URLSearchParams(window.location.search);
    if (params.get("autostart") === "1") {
      enableCamera().then((ok) => {
        if (ok && params.get("play") === "1") startGame();
      });
    }
  }

  init();
})();
