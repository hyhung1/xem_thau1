@echo off
title Tender Search System
color 0A

echo =====================================
echo    TENDER SEARCH SYSTEM
echo    Auto-Launch Edition
echo =====================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

:: Check if Node.js is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js is not installed or not in PATH
    echo Please install Node.js 14 or higher
    pause
    exit /b 1
)

:: Install Python dependencies if needed
echo Checking Python dependencies...
pip show fastapi >nul 2>&1
if errorlevel 1 (
    echo Installing Python dependencies...
    pip install -r requirements.txt
    echo.
)

:: Install frontend dependencies if needed
if not exist "frontend\node_modules" (
    echo Installing frontend dependencies...
    cd frontend
    npm install
    cd ..
    echo.
)

echo Starting Backend and Frontend Servers...
echo Frontend will be available at: http://localhost:1600
echo Backend will be available at: http://localhost:8200
echo.
echo The web browser will open automatically in a few seconds...
echo.

:: Start frontend in the background on port 1600
cd frontend
echo Starting frontend on port 1600...
start /b cmd /c "set PORT=1600 && npm run start"
cd ..

:: Wait a moment for frontend to initialize
timeout /t 5 /nobreak >nul

:: Auto-open the web browser
echo Opening web browser...
timeout /t 3 /nobreak >nul
start "" "http://localhost:1600"
echo Browser launched at http://localhost:1600
echo.

:: Start backend in the current window
echo Starting backend server in the main window...
python backend.py

echo.
echo =====================================
echo    APPLICATION SHUTDOWN
echo =====================================
echo.
echo When you close this window, you may need to manually stop the 'node.exe' process.
echo Press any key to exit.
pause >nul
