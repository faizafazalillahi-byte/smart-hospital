@echo off
REM ===== Dono AI models ka dataset banata hai aur train karta hai (2 se 3 minute) =====
cd /d "%~dp0"
call backend\venv\Scripts\activate.bat
echo.
echo [1/4] Wait-time dataset...
python backend\ml\generate_dataset.py
echo.
echo [2/4] Wait-time model train ho raha hai...
python backend\ml\train_wait_model.py
echo.
echo [3/4] Triage dataset...
python backend\ml\generate_triage_dataset.py
echo.
echo [4/4] Triage model train ho raha hai...
python backend\ml\train_triage_model.py
echo.
echo Mukammal. Graphs aur metrics backend\ml\reports folder me hain. Backend dobara chalayein.
pause
