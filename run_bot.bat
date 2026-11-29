@echo off
title Remin - UTBK Assistant Discord Bot
echo ========================================================
echo         REMIN DISCORD BOT - WINDOWS RUNNER
echo ========================================================
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment 'venv' not found!
    echo Please create it first: python -m venv venv
    pause
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] .env file not found!
    echo Please copy .env.example to .env and configure your DISCORD_TOKEN.
    pause
    exit /b 1
)

echo Starting Remin with auto-restart on crash...
:loop
venv\Scripts\python.exe main.py
echo [WARNING] Remin exited or crashed. Restarting in 5 seconds... (Press Ctrl+C to stop)
timeout /t 5 >nul
goto loop
