@echo off
REM ===== Dono AI models ka dataset banata hai aur train karta hai (2 se 3 minute) =====
cd /d "%~dp0"
call backend\venv\Scripts\activate.bat
echo.
echo [1/5] Wait-time dataset...
python ml\generate_dataset.py
echo.
echo [2/5] Wait-time model train ho raha hai...
python ml\train_wait_model.py
echo.
echo [3/5] Triage dataset...
python ml\generate_triage_dataset.py
echo.
echo [4/5] Triage model train ho raha hai...
python ml\train_triage_model.py
echo.
echo [5/5] Queue simulation chal rahi hai...
python ml\simulate_queue.py
echo.
echo Mukammal. Graphs aur metrics ml\reports folder me hain. Backend dobara chalayein.
pause
