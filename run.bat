@echo off
setlocal
cd /d "%~dp0"
echo =====================================================================
echo   JARVIS Dynamic Island Edition - Starting...
echo   Made by - Soumya shrichandani
echo =====================================================================
echo.

if exist ".venv\Scripts\python.exe" (
    set "PYEXE=.venv\Scripts\python.exe"
) else (
    set "PYEXE=python"
)

"%PYEXE%" main.py
if errorlevel 1 (
    echo.
    echo [ERROR] JARVIS exited with code %errorlevel%.
    pause
)
