@echo off
REM ===== Database ki tables banata hai aur demo data (doctors, reception, admin) bharta hai =====
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
echo.
echo Tables ban rahi hain...
python create_tables.py
if errorlevel 1 (
    echo.
    echo GHALTI: Database se connection nahi hua. Check karein: pgAdmin me smart_hospital database bana hai, aur backend\.env me password sahi hai.
    pause
    exit /b 1
)
echo.
echo Demo data bhara ja raha hai...
python seed_demo.py
echo.
pause
