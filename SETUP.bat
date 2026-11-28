@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"

echo ==========================================================
echo     FinFortify AI - Portable Windows Environment Setup
echo              Protect. Predict. Prosper.
echo ==========================================================
echo.

set "PY_CMD="
set "PY_ARGS="

py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if !errorlevel! equ 0 (
    set "PY_CMD=py"
    set "PY_ARGS=-3"
    goto :python_found
)

python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if !errorlevel! equ 0 (
    set "PY_CMD=python"
    set "PY_ARGS="
    goto :python_found
)

echo [ERROR] Python 3.10 or higher was not found or could not be executed.
echo         Please install Python 3.10 - 3.13 from https://www.python.org/downloads/
echo         and ensure "Add Python to PATH" is checked during installation.
call :maybe_pause
exit /b 1

:python_found
echo [1/4] Detected supported Python interpreter:
!PY_CMD! !PY_ARGS! --version
if !errorlevel! neq 0 (
    echo [ERROR] Failed to query Python version.
    call :maybe_pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [2/4] Creating virtual environment in .venv ...
    !PY_CMD! !PY_ARGS! -m venv .venv
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to create Python virtual environment ^(.venv^).
        call :maybe_pause
        exit /b 1
    )
) else (
    echo.
    echo [2/4] Using existing virtual environment in .venv
)

echo.
echo [3/4] Upgrading pip and installing dependencies from requirements.txt ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if !errorlevel! neq 0 (
    echo [ERROR] Failed to upgrade pip inside .venv.
    call :maybe_pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if !errorlevel! neq 0 (
    echo [ERROR] Failed to install packages from requirements.txt.
    echo         Check your internet connection or Python version compatibility.
    call :maybe_pause
    exit /b 1
)

echo.
echo [4/4] Verifying core runtime and test packages ...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, pandas, numpy, sklearn, httpx, pytest; print('All core modules imported successfully.')"
if !errorlevel! neq 0 (
    echo [ERROR] Dependency verification failed. One or more required modules could not be imported.
    call :maybe_pause
    exit /b 1
)

echo.
echo ==========================================================
echo  Setup complete! Run START.bat to launch FinFortify AI.
echo ==========================================================
call :maybe_pause
exit /b 0

:maybe_pause
if /i "%FINFORTIFY_NO_PAUSE%"=="1" exit /b 0
echo %cmdcmdline% | find /i "%~nx0" >nul
if %errorlevel%==0 pause
exit /b 0
