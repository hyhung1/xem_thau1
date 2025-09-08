@echo off
title Tender System - Simple Launcher
color 0A
echo.
echo =====================================
echo    TENDER SYSTEM - SIMPLE START
echo =====================================
echo.

:: Kill any existing processes on our ports
echo [1/6] Cleaning up existing processes...
taskkill /f /im python.exe >nul 2>&1
taskkill /f /im node.exe >nul 2>&1
timeout /t 2 /nobreak >nul

:: Activate virtual environment
echo [2/6] Activating virtual environment...
call activate cp_chatai1 >nul 2>&1
if errorlevel 1 (
    echo ERROR: Cannot activate virtual environment 'cp_chatai1'
    echo Please create it with: conda create -n cp_chatai1 python=3.8
    echo.
    pause
    exit /b 1
)

:: Install cross-env if needed (simple check)
echo [3/6] Checking frontend dependencies...
cd frontend
if not exist "node_modules\cross-env" (
    echo Installing cross-env...
    npm install cross-env --silent
)
cd ..

:: Start backend
echo [4/6] Starting backend server...
start "Backend Server" /min cmd /c "python backend.py & pause"
echo Waiting for backend to start...
timeout /t 8 /nobreak >nul

:: Start frontend
echo [5/6] Starting frontend server...
cd frontend
start "Frontend Server" /min cmd /c "npm start & pause"
cd ..
echo Waiting for frontend to start...
timeout /t 12 /nobreak >nul

:: Open browser
echo [6/6] Opening browser...
start http://localhost:1600

echo.
echo =====================================
echo    SERVERS STARTED SUCCESSFULLY!
echo =====================================
echo.
echo Frontend: http://localhost:1600
echo Backend:  http://localhost:8200
echo.
echo Both servers are running in separate windows.
echo Close those windows to stop the servers.
echo.
echo This window will stay open for monitoring.
echo Press any key to stop all servers and exit...
pause >nul

:: Cleanup when user presses a key
echo.
echo Stopping all servers...
taskkill /f /im python.exe >nul 2>&1
taskkill /f /im node.exe >nul 2>&1
echo Done! All servers stopped.
timeout /t 2 /nobreak >nul
