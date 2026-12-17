@echo off
REM ===== Creates the database tables and fills in demo data (doctors, reception, admin) =====
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
echo.
echo Creating tables...
python create_tables.py
if errorlevel 1 (
    echo.
    echo ERROR: Could not connect to the database. Check that the smart_hospital database exists in pgAdmin and that the password in backend\.env is correct.
    pause
    exit /b 1
)
echo.
echo Filling in demo data...
python seed_demo.py
echo.
pause
