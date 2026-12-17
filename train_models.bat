@echo off
REM ===== Creates the datasets and trains both AI models (2 to 3 minutes) =====
cd /d "%~dp0"
call backend\venv\Scripts\activate.bat
echo.
echo [1/5] Wait-time dataset...
python ml\generate_dataset.py
echo.
echo [2/5] Training the wait-time model...
python ml\train_wait_model.py
echo.
echo [3/5] Triage dataset...
python ml\generate_triage_dataset.py
echo.
echo [4/5] Training the triage model...
python ml\train_triage_model.py
echo.
echo [5/5] Running the queue simulation...
python ml\simulate_queue.py
echo.
echo Done. Graphs and metrics are in the ml\reports folder. Restart the backend.
pause
