@echo off
cd /d "%~dp0"
title Install Dependencies

echo ============================================
echo   Install Python Dependencies
echo ============================================
echo.

set "VENV_DIR=%~dp0env"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [1/3] Creating virtual environment ...
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [ERROR] Failed to create venv. Need Python 3.10+
        pause
        exit /b 1
    )
) else (
    echo [1/3] Virtual env already exists.
)

echo [2/3] Upgrading pip ...
"%VENV_PY%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple

echo [3/3] Installing packages ...
"%VENV_PY%" -m pip install django==6.0.4 mysqlclient==2.2.8 pillow numpy matplotlib wordcloud jieba -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo ============================================
echo Done! Now run "start.bat" to launch system.
echo ============================================
pause
