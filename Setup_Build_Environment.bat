@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title AutoPost Pro - Build Environment Setup

set "RUNTIME_PYTHON=%CD%\.venv\Scripts\python.exe"
set "BUILD_PYTHON=%CD%\.build-venv\Scripts\python.exe"

echo ============================================================
echo  AutoPost Pro - Build Environment Setup
echo ============================================================
echo.

if not exist "%RUNTIME_PYTHON%" (
    echo [ERROR] Chua co .venv runtime.
    echo Hay chay Setup_AutoPost.bat truoc.
    call :pause_if_needed
    exit /b 40
)

if not exist "%BUILD_PYTHON%" (
    echo [1/4] Tao .build-venv tach biet...
    "%RUNTIME_PYTHON%" -m venv .build-venv
    if errorlevel 1 (
        echo [ERROR] Khong tao duoc .build-venv.
        call :pause_if_needed
        exit /b 41
    )
) else (
    echo [1/4] .build-venv da ton tai.
)

echo.
echo [2/4] Cap nhat pip/setuptools/wheel...
"%BUILD_PYTHON%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (
    echo [ERROR] Khong cap nhat duoc build environment.
    call :pause_if_needed
    exit /b 42
)

echo.
echo [3/4] Cai runtime dependency da lock...
"%BUILD_PYTHON%" -m pip install -r requirements.lock.txt
if errorlevel 1 (
    echo [ERROR] Cai runtime dependency that bai.
    call :pause_if_needed
    exit /b 43
)

echo.
echo [4/4] Cai build-only dependency...
"%BUILD_PYTHON%" -m pip install -r requirements-build.txt
if errorlevel 1 (
    echo [ERROR] Cai PyInstaller/build dependency that bai.
    call :pause_if_needed
    exit /b 44
)

"%BUILD_PYTHON%" -m pip check
if errorlevel 1 (
    echo [ERROR] Build environment co dependency conflict.
    call :pause_if_needed
    exit /b 45
)

echo.
echo [OK] Build environment san sang.
echo Tiep theo chay Build_Test_EXE.bat.
echo.
call :pause_if_needed
exit /b 0

:pause_if_needed
if not "%AUTOPOST_BUILD_NO_PAUSE%"=="1" pause
exit /b 0
