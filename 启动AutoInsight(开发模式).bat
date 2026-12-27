@echo off
rem AutoInsight AI - dev mode (vite dev server 5300 + backend 8301)
cd /d %~dp0backend
start "AutoInsight Backend" cmd /k "set PORT=8301&& python -m uvicorn app.main:app --host 0.0.0.0 --port 8301"
cd /d %~dp0frontend
start "AutoInsight Frontend" cmd /k "npm run dev -- --host"
echo Dev UI: http://localhost:5300  (phone: http://YOUR-PC-IP:5300)
pause