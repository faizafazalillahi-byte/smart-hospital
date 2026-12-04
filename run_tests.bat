@echo off
REM ===== Backend ke automatic tests chalata hai =====
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
python -m pytest -q
pause
