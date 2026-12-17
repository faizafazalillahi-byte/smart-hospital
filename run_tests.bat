@echo off
REM ===== Runs the backend automatic tests =====
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
python -m pytest -q
pause
