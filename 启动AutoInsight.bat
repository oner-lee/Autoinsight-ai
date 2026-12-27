@echo off
rem AutoInsight AI - one-click start (production mode, backend serves built PWA)
cd /d %~dp0backend
set PORT=8301
echo Starting AutoInsight AI on http://localhost:8301
echo Phone access: http://YOUR-PC-IP:8301 (same Wi-Fi)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8301
pause