@echo off
REM ===== Runs the website: http://localhost:5173 =====
cd /d "%~dp0frontend"
call npm run dev
pause
