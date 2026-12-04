@echo off
REM ===== Backend server chalata hai: http://127.0.0.1:8000/docs =====
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
uvicorn app.main:app --reload
pause
