@echo off
setlocal EnableExtensions
title RockPaperScissorsCV - Stop
cd /d "%~dp0"

set "PORT=%~1"
if not defined PORT set "PORT=5000"
set "ROOT=%~dp0"
set "PIDFILE=%ROOT%logs\server-%PORT%.pid"

echo ============================================================
echo   RockPaperScissorsCV - hentikan server
echo ============================================================
echo.

set "FOUND="
set "FILEPID="
if exist "%PIDFILE%" set /p FILEPID=<"%PIDFILE%"
if defined FILEPID call :try_stop "%FILEPID%"
if defined FOUND goto :done

rem --- cari proses yang mendengarkan port ini ---
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
  if not defined FOUND call :try_stop "%%P"
)
if defined FOUND goto :done

echo [!] Tidak ada server RockPaperScissorsCV di port %PORT%.
goto :done

:done
if exist "%PIDFILE%" del "%PIDFILE%" >nul 2>&1
echo.
ping -n 3 127.0.0.1 >nul
exit /b 0

:try_stop
set "CANDIDATE=%~1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Get-CimInstance Win32_Process -Filter 'ProcessId=%CANDIDATE%' -ErrorAction SilentlyContinue; if (-not $p) { exit 2 } elseif ($p.CommandLine -match 'app\.py') { exit 0 } else { exit 1 }"
if errorlevel 2 exit /b 0
if errorlevel 1 (
  echo [.] PID %CANDIDATE% bukan server ini, dilewati.
  exit /b 0
)

taskkill /PID %CANDIDATE% /F /T >nul 2>&1
if errorlevel 1 (
  echo [X] Gagal menghentikan PID %CANDIDATE%. Coba jalankan sebagai Administrator.
  exit /b 0
)

echo [OK] Server dihentikan - PID %CANDIDATE%.
set "FOUND=1"
exit /b 0
