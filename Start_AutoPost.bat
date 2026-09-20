@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title AutoPost Pro Server

set "VENV_PYTHON=%CD%\.venv\Scripts\python.exe"
set "AUTOPOST_LAUNCH_MODE=bat"

if not exist "%VENV_PYTHON%" (
    echo ============================================================
    echo  AutoPost Pro chua duoc setup tren may nay.
    echo ============================================================
    echo.
    echo Hay chay Setup_AutoPost.bat mot lan truoc khi Start.
    echo.
    pause
    exit /b 20
)

echo Dang kiem tra moi truong AutoPost Pro...
"%VENV_PYTHON%" tools\team_environment.py
if errorlevel 1 (
    echo.
    echo [ERROR] Moi truong chua san sang. Hay chay lai Setup_AutoPost.bat.
    pause
    exit /b 21
)

if "%AUTOPOST_START_CHECK_ONLY%"=="1" (
    echo.
    echo [OK] Start preflight thanh cong. Khong khoi dong server do dang o check-only mode.
    exit /b 0
)

echo.
echo Dang khoi dong AutoPost Pro...
"%VENV_PYTHON%" main.py
set "APP_EXIT=%ERRORLEVEL%"

if not "%APP_EXIT%"=="0" (
    echo.
    echo [ERROR] AutoPost Pro da dung voi exit code %APP_EXIT%.
    echo Neu day la loi moi truong, chay lai Setup_AutoPost.bat.
    pause
)

exit /b %APP_EXIT%
