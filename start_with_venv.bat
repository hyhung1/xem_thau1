@echo off
title Tender Search System
setlocal EnableDelayedExpansion

echo =====================================
echo    TENDER SEARCH SYSTEM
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

:: Activate virtual environment
echo Activating virtual environment...
call activate cp_chatai1
if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment 'cp_chatai1'
    echo Please make sure the virtual environment exists
    echo You can create it with: conda create -n cp_chatai1 python=3.8
    pause
    exit /b 1
)
echo Virtual environment 'cp_chatai1' activated successfully!
echo.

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

:: Start frontend in the background on port 1600
cd frontend
echo Starting frontend on port 1600...
start /b cmd /c "set PORT=1600 && npm run start"
cd ..

:: Wait a moment for frontend to initialize
timeout /t 5 /nobreak >nul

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
