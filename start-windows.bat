@echo off
title TaskAFDY Work Management - Local App
cd /d "%~dp0"
where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    py -3 launch.py
) else (
    where python >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        python launch.py
    ) else (
        echo.
        echo Python 3.10 or later is needed to run TaskAFDY.
        echo Install Python from https://www.python.org/downloads/
        echo Choose Add Python to PATH during installation.
    )
)
echo.
pause
