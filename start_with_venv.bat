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
) else (
    echo Checking for missing frontend dependencies...
    cd frontend
    if not exist "node_modules\cross-env" (
        echo Installing missing cross-env package...
        npm install cross-env@^7.0.3 --silent
        if errorlevel 1 (
            echo Warning: Failed to install cross-env, but continuing...
        )
    )
    cd ..
)

echo Starting Backend and Frontend Servers...

:: Clean up any existing processes on our ports (simplified)
echo Cleaning up existing processes...
taskkill /f /im python.exe >nul 2>&1
taskkill /f /im node.exe >nul 2>&1
timeout /t 2 /nobreak >nul
echo Port cleanup completed.

:: Start backend first (in background) to ensure it's ready for frontend
echo Starting backend server...
start "Backend Server" /min cmd /c "python backend.py & pause"
echo Backend server started in separate window...
echo Waiting for backend to initialize...
timeout /t 8 /nobreak >nul
echo Backend should be ready now.

:: Now start frontend
echo Starting frontend server...
cd frontend
start "Frontend Server" /min cmd /c "npm start & pause"
cd ..
echo Frontend server started in separate window...
echo Waiting for frontend to initialize...
timeout /t 12 /nobreak >nul
echo Frontend should be ready now.

echo.
echo =====================================
echo    SERVERS SUCCESSFULLY STARTED
echo =====================================
echo 🌐 Frontend: http://localhost:1600
echo 🔧 Backend:  http://localhost:8200
echo 📚 API Docs: http://localhost:8200/docs
echo =====================================
echo.

:: Open browser automatically
echo Opening web browser...
timeout /t 3 /nobreak >nul
start http://localhost:1600
echo ✅ Browser opened to http://localhost:1600

echo.
echo Both servers are running in separate windows.
echo Close those windows to stop the servers.
echo.
echo Press any key to stop all servers and exit...
pause >nul

echo.
echo =====================================
echo    APPLICATION SHUTDOWN
echo =====================================
echo.
echo Stopping all servers...

:: Kill any remaining Node.js processes (frontend)
echo Stopping frontend server (Node.js processes)...
taskkill /f /im node.exe >nul 2>&1
if not errorlevel 1 echo ✅ Frontend server stopped

:: Kill any remaining Python processes (backend)
echo Stopping backend server (Python processes)...
taskkill /f /im python.exe >nul 2>&1
if not errorlevel 1 echo ✅ Backend server stopped

echo.
echo All servers have been stopped.
echo Press any key to exit.
pause >nul
