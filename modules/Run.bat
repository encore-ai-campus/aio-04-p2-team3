@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0.." || exit /b 1

if not exist ".venv\Scripts\python.exe" (
    set "PYTHON_LAUNCHER=py -3.12"
    py -3.12 -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>&1
    if errorlevel 1 (
        set "PYTHON_LAUNCHER=python3.12"
        python3.12 -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>&1
        if errorlevel 1 (
            echo Python 3.12 is required. Install it, then run Run.bat again.
            exit /b 1
        )
    )
    !PYTHON_LAUNCHER! -m venv .venv
    if errorlevel 1 exit /b 1
)

".venv\Scripts\python.exe" -c "import sys; assert sys.version_info[:2] == (3, 12)" >nul 2>&1
if errorlevel 1 (
    echo The existing .venv does not use Python 3.12.
    echo Remove .venv and run Run.bat again.
    exit /b 1
)

".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m ensurepip --upgrade
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed. See the pip error above.
    echo Close any other Run.bat or pip process using this folder, then retry.
    pause
    exit /b 1
)

echo Open http://127.0.0.1:8005/ui/ after the server starts.
set "PYTHONPATH=%CD%\modules;%PYTHONPATH%"
".venv\Scripts\python.exe" -m uvicorn modules.app:app --host 127.0.0.1 --port 8005
exit /b %errorlevel%
