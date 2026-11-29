@echo off
setlocal EnableExtensions
title RockPaperScissorsCV - Start
cd /d "%~dp0"

set "PORT=%~1"
if not defined PORT set "PORT=5000"
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"
set "LOGDIR=%ROOT%logs"
set "PIDFILE=%LOGDIR%\server-%PORT%.pid"
set "URL=http://127.0.0.1:%PORT%/"

echo ============================================================
echo   RockPaperScissorsCV - mulai server demo
echo ============================================================
echo.

if not exist "%PY%" (
  echo [X] Python venv tidak ditemukan:
  echo     %PY%
  echo     Buat environment dulu, lihat README bagian "Menjalankan".
  echo.
  pause
  exit /b 1
)

if not exist "%ROOT%models\hand_landmarker.task" (
  echo [X] Model tidak ditemukan: models\hand_landmarker.task
  echo     Unduh dulu, lihat README bagian "Model".
  echo.
  pause
  exit /b 1
)

rem --- server sudah jalan? ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r = Invoke-WebRequest -Uri '%URL%api/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
if not errorlevel 1 (
  echo [!] Server sudah berjalan di %URL%
  call :open_browser
  exit /b 0
)

rem --- port dipakai aplikasi lain? ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if not errorlevel 1 (
  echo [X] Port %PORT% sudah dipakai aplikasi lain.
  echo     Coba port lain, misalnya: start.bat 5001
  echo.
  pause
  exit /b 1
)

if not exist "%LOGDIR%" mkdir "%LOGDIR%"

echo [*] Menjalankan server di port %PORT% ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; $p = Start-Process -FilePath '%PY%' -ArgumentList @('-u','app.py','--port','%PORT%') -WorkingDirectory '%ROOT%' -WindowStyle Hidden -RedirectStandardOutput '%LOGDIR%\server-%PORT%.log' -RedirectStandardError '%LOGDIR%\server-%PORT%.err.log' -PassThru; Set-Content -Path '%PIDFILE%' -Value $p.Id -Encoding ASCII"
if not exist "%PIDFILE%" (
  echo [X] Gagal menjalankan server. Cek folder logs.
  echo.
  pause
  exit /b 1
)

set /p SERVER_PID=<"%PIDFILE%"
echo [*] PID server: %SERVER_PID%
echo [*] Menunggu server siap ...

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok = $false; for ($i = 0; $i -lt 40; $i++) { try { $r = Invoke-WebRequest -Uri '%URL%api/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { $ok = $true; break } } catch {} ; Start-Sleep -Milliseconds 500 }; if ($ok) { exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo.
  echo [X] Server tidak merespons dalam 20 detik.
  echo     Log error terakhir:
  powershell -NoProfile -Command "Get-Content -Path '%LOGDIR%\server-%PORT%.err.log' -Tail 15 -ErrorAction SilentlyContinue"
  echo.
  echo     Hentikan proses dengan: stop.bat
  echo.
  pause
  exit /b 1
)

echo.
echo [OK] Server siap: %URL%
echo      Log  : %LOGDIR%\server-%PORT%.log
echo      Stop : stop.bat
echo.
call :open_browser
ping -n 4 127.0.0.1 >nul
exit /b 0

:open_browser
if /i "%RPS_NO_BROWSER%"=="1" exit /b 0
start "" "%URL%"
exit /b 0
