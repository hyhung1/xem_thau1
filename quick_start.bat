@echo off
title Quick Tender System Launcher
echo =====================================
echo    QUICK TENDER SYSTEM LAUNCHER
echo =====================================
echo.

:: Kill any existing processes on our ports
echo Cleaning up any existing processes...
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| find ":8200"') do (
    taskkill /pid %%a /f >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| find ":1600"') do (
    taskkill /pid %%a /f >nul 2>&1
)

:: Activate virtual environment
echo Activating virtual environment...
call activate cp_chatai1 >nul 2>&1
if errorlevel 1 (
    echo ❌ Failed to activate virtual environment 'cp_chatai1'
    echo Please ensure conda/miniconda is installed and the environment exists.
    pause
    exit /b 1
)

:: Start backend
echo Starting backend server...
start /min python backend.py
echo Waiting for backend to start...
timeout /t 5 /nobreak >nul

:: Install cross-env if needed
cd frontend
npm list cross-env >nul 2>&1
if errorlevel 1 (
    echo Installing cross-env package...
    npm install cross-env@^7.0.3
)
cd ..

:: Start frontend
echo Starting frontend server...
cd frontend
start /min npm start
cd ..
echo Waiting for frontend to start...
timeout /t 10 /nobreak >nul

:: Open browser
echo Opening browser...
start http://localhost:1600

echo.
echo =====================================
echo    SERVERS STARTED
echo =====================================
echo 🌐 Frontend: http://localhost:1600
echo 🔧 Backend:  http://localhost:8200
echo =====================================
echo.
echo Press any key to stop all servers...
pause >nul

:: Cleanup
echo Stopping servers...
taskkill /f /im python.exe >nul 2>&1
taskkill /f /im node.exe >nul 2>&1
echo Done!
