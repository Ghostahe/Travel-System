@echo off
cd /d "%~dp0"
title MySQL 8 Setup for Travel System

echo ============================================
echo   MySQL 8 Setup - First time only
echo ============================================
echo.

set "MYSQL_HOME=F:\tools\mysql8\mysql-8.0.29-winx64"
set "MYSQL_EXE=%MYSQL_HOME%\bin\mysql.exe"
set "TMPPWD=f#MHM;OeA0af"
set "SQLFILE=%~dp0..\data.sql"

netstat -ano | findstr ":3307" >nul 2>&1
if %errorlevel% equ 0 (
    echo [1/3] MySQL 8 already running on 3307.
) else (
    echo [1/3] Starting MySQL 8 ...
    start "" /b "%MYSQL_HOME%\bin\mysqld.exe" --defaults-file="%MYSQL_HOME%\my.ini"
    ping -n 9 127.0.0.1 >nul
)

echo [2/3] Setting root password to 123456 ...
"%MYSQL_EXE%" -u root -P3307 --connect-expired-password -p"%TMPPWD%" -e "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '123456'; FLUSH PRIVILEGES;" >nul 2>&1

"%MYSQL_EXE%" -u root -p123456 -P3307 -e "SELECT VERSION();" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Cannot connect. MySQL may not be running.
    pause
    exit /b 1
)
echo       Password OK.

echo [3/3] Importing database ...
"%MYSQL_EXE%" -u root -p123456 -P3307 --default-character-set=utf8 --force < "%SQLFILE%" 2>nul
echo       Import done.

echo.
echo ============================================
echo Done! Now double-click "start.bat" to run.
echo Visit: http://127.0.0.1:8000
echo ============================================
pause
