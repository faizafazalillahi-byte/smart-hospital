@echo off
REM ===== Pehli baar ka setup: libraries install karta hai =====
cd /d "%~dp0"
echo.
echo ===== Smart Hospital: pehli baar ka setup =====

echo.
echo [1/4] Backend ki virtual environment banai ja rahi hai...
cd backend
if not exist venv\Scripts\activate.bat (
    python -m venv venv
)
if not exist venv\Scripts\activate.bat (
    echo.
    echo GHALTI: Python nahi mila. Python 3.11 ya 3.12 install karein aur install karte waqt "Add python.exe to PATH" tick karein.
    pause
    exit /b 1
)
call venv\Scripts\activate.bat

echo.
echo [2/4] Backend ki libraries install ho rahi hain, 3 se 8 minute lag sakte hain...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo GHALTI: Libraries install nahi hui. Internet check karein aur upar ka lal error mujhe bhej dein.
    pause
    exit /b 1
)
pip install -r requirements-dev.txt
pip install -r ..\ml\requirements.txt

echo.
echo [3/4] .env file check ho rahi hai...
python make_env.py

echo.
echo [4/4] Frontend ki libraries install ho rahi hain...
cd ..\frontend
call npm install
if errorlevel 1 (
    echo.
    echo GHALTI: npm install nahi hua. Node.js install hai? node -v likh kar check karein, version 20.19 ya 22.12 se bada chahiye.
    pause
    exit /b 1
)

echo.
echo ===== Setup mukammal =====
echo Agla kaam: backend\.env me password likhein, phir init_database.bat chalayein.
pause
