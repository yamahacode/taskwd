@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 backup_local.py
) else (
    python backup_local.py
)
echo.
pause
