@echo off
REM ===== First-time setup: installs the libraries =====
cd /d "%~dp0"
echo.
echo ===== Smart Hospital: first-time setup =====

echo.
echo [1/4] Creating the backend virtual environment...
cd backend
if not exist venv\Scripts\activate.bat (
    python -m venv venv
)
if not exist venv\Scripts\activate.bat (
    echo.
    echo ERROR: Python not found. Install Python 3.11 or 3.12 and tick "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat

echo.
echo [2/4] Installing backend libraries. This can take 3 to 8 minutes...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Libraries were not installed. Check your internet connection and send the red error above to the team.
    pause
    exit /b 1
)
pip install -r requirements-dev.txt
pip install -r ..\ml\requirements.txt

echo.
echo [3/4] Checking the .env file...
python make_env.py

echo.
echo [4/4] Installing frontend libraries...
cd ..\frontend
call npm install
if errorlevel 1 (
    echo.
    echo ERROR: npm install failed. Is Node.js installed? Check with node -v. The version must be 20.19 or 22.12 or newer.
    pause
    exit /b 1
)

echo.
echo ===== Setup complete =====
echo Next step: write the password in backend\.env, then run init_database.bat.
pause
