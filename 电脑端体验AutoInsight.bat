@echo off
rem AutoInsight AI - one-click desktop experience (ASCII only for cmd compatibility)
cd /d %~dp0backend

echo ============================================
echo   AutoInsight AI - Intelligence Radar
echo ============================================
echo.

rem -- If backend already running, just open browser --
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://127.0.0.1:8301/api/health -TimeoutSec 2 -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if %errorlevel%==0 (
    echo [OK] Backend already running, opening browser...
    start "" http://localhost:8301
    timeout /t 2 >nul
    exit /b
)

rem -- Check Python --
where python >nul 2>nul
if not %errorlevel%==0 (
    echo [ERROR] Python not found. Install Python 3.10+ and add to PATH.
    pause
    exit /b 1
)

rem -- Build frontend if dist missing --
if not exist "%~dp0frontend\dist\index.html" (
    echo [INFO] Frontend not built yet, building with Node.js ...
    pushd "%~dp0frontend"
    call npm install
    call npm run build
    popd
)

echo [START] Backend on port 8301 (new window; close it to stop service)...
start "AutoInsight Backend 8301" cmd /k "set PORT=8301&& python -m uvicorn app.main:app --host 0.0.0.0 --port 8301"

echo [WAIT] Waiting for backend health...
set /a TRIES=0
:waitloop
set /a TRIES+=1
if %TRIES% GTR 30 goto waitfail
timeout /t 1 >nul
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://127.0.0.1:8301/api/health -TimeoutSec 2 -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if not %errorlevel%==0 goto waitloop

echo.
echo [OK] Service ready!
echo   PC:    http://localhost:8301
echo   Phone: http://YOUR-PC-IP:8301  (same Wi-Fi)
echo.
start "" http://localhost:8301
timeout /t 3 >nul
exit /b

:waitfail
echo [ERROR] Backend not ready in 30s. Check the backend window for errors.
pause
exit /b 1