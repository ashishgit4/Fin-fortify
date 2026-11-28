@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment ^(.venv\Scripts\python.exe^) not found.
    echo         Please run SETUP.bat first to install dependencies.
    call :maybe_pause
    exit /b 1
)

if not exist "run.py" (
    echo [ERROR] run.py was not found in "%~dp0".
    call :maybe_pause
    exit /b 1
)

echo Starting FinFortify AI ^(Protect. Predict. Prosper.^)...
".venv\Scripts\python.exe" run.py --background --open-browser
set "EXIT_CODE=!errorlevel!"
if !EXIT_CODE! neq 0 (
    echo.
    echo [ERROR] FinFortify AI exited with an error ^(code !EXIT_CODE!^).
    call :maybe_pause
    exit /b !EXIT_CODE!
)

call :maybe_pause
exit /b 0

:maybe_pause
if /i "%FINFORTIFY_NO_PAUSE%"=="1" exit /b 0
echo %cmdcmdline% | find /i "%~nx0" >nul
if %errorlevel%==0 pause
exit /b 0
