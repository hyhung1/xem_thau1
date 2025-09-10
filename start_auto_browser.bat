@echo off
title Tender Search System - Auto Browser Launch
color 0A

echo =====================================
echo    TENDER SEARCH SYSTEM
echo    Auto-Browser Launch Edition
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

echo =====================================
echo Starting Backend and Frontend Servers...
echo =====================================
echo Frontend: http://localhost:1600
echo Backend:  http://localhost:8200
echo.
echo [Auto-Launch] Browser will open automatically!
echo =====================================
echo.

:: Start frontend in the background on port 1600
cd frontend
echo [1/3] Starting frontend server on port 1600...
start /b cmd /c "set PORT=1600 && npm run start"
cd ..

:: Wait for frontend to initialize
echo [2/3] Waiting for frontend to initialize...
timeout /t 8 /nobreak >nul

:: Auto-open the web browser with multiple fallback methods
echo [3/3] Launching web browser...
echo.

:: Method 1: Try default browser
start "" "http://localhost:1600"

:: Method 2: Try Chrome if available
where chrome >nul 2>&1
if %errorlevel%==0 (
    echo Detected Chrome browser
    start chrome "http://localhost:1600"
) else (
    :: Method 3: Try Edge
    where msedge >nul 2>&1
    if %errorlevel%==0 (
        echo Detected Edge browser
        start msedge "http://localhost:1600"
    ) else (
        :: Method 4: Try Firefox
        where firefox >nul 2>&1
        if %errorlevel%==0 (
            echo Detected Firefox browser
            start firefox "http://localhost:1600"
        )
    )
)

echo.
echo =====================================
echo    BROWSER LAUNCHED SUCCESSFULLY!
echo =====================================
echo.
echo Application is now running at:
echo    http://localhost:1600
echo.
echo If the browser didn't open, please manually visit:
echo    http://localhost:1600
echo.
echo =====================================
echo.

:: Start backend in the current window
echo Starting backend server (main process)...
echo.
python backend.py

echo.
echo =====================================
echo    APPLICATION SHUTDOWN
echo =====================================
echo.
echo When you close this window, you may need to manually stop the 'node.exe' process.
echo Press any key to exit.
pause >nul
