@echo off
title Tender System - Easy Start
echo.
echo Starting Tender System...
echo.

:: Clean up
taskkill /f /im python.exe >nul 2>&1
taskkill /f /im node.exe >nul 2>&1

:: Activate environment
call activate cp_chatai1
if errorlevel 1 (
    echo ERROR: Virtual environment not found!
    pause
    exit
)

:: Start servers
echo Starting backend...
start "Backend" cmd /k "python backend.py"

echo Starting frontend...
cd frontend
start "Frontend" cmd /k "npm start"
cd ..

:: Wait and open browser
timeout /t 10 /nobreak >nul
start http://localhost:1600

echo.
echo Servers started! Check the Backend and Frontend windows.
echo Press any key to exit this launcher...
pause >nul
