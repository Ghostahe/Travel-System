@echo off
cd /d "%~dp0"
title TravelRecommendationSystem - Django Server

echo ============================================
echo   Travel Recommendation System - Start
echo ============================================
echo.

set "PROJ_DIR=%~dp0Travel"
set "VENV_PY=%~dp0env\Scripts\python.exe"
set "MYSQL_HOME=F:\tools\mysql8\mysql-8.0.29-winx64"

if not exist "%VENV_PY%" (
    echo [ERROR] Virtual env not found: %VENV_PY%
    pause
    exit /b 1
)

if not exist "%PROJ_DIR%\manage.py" (
    echo [ERROR] manage.py not found: %PROJ_DIR%\manage.py
    pause
    exit /b 1
)

REM --- Start MySQL 8 on port 3307 if not running ---
netstat -ano | findstr ":3307" >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] Starting MySQL 8 on port 3307 ...
    start "" /b "%MYSQL_HOME%\bin\mysqld.exe" --defaults-file="%MYSQL_HOME%\my.ini"
    echo [INFO] Waiting for MySQL to be ready...
    ping -n 9 127.0.0.1 >nul
)

cd /d "%PROJ_DIR%"

echo [INFO] Starting Django server ...
echo Open browser: http://127.0.0.1:8000
echo Press Ctrl+C to stop.
echo --------------------------------------------

"%VENV_PY%" manage.py runserver 0.0.0.0:8000

echo.
echo --------------------------------------------
echo Server stopped.
pause
