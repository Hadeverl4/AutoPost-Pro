@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title AutoPost Pro - Database Setup

set "VENV_PYTHON=%CD%\.venv\Scripts\python.exe"

echo ============================================================
echo  AutoPost Pro - Database Setup
echo ============================================================
echo.
echo Muc tieu: provision PostgreSQL cho full persistent test.
echo Script KHONG tu cai PostgreSQL va KHONG bat real publishing.
echo.

if not exist "%VENV_PYTHON%" (
    echo [ERROR] Chua co .venv.
    echo Hay chay Setup_AutoPost.bat truoc.
    call :pause_if_needed
    exit /b 30
)

if not exist ".env" (
    echo [ERROR] Chua co .env.
    echo Hay chay Setup_AutoPost.bat truoc.
    call :pause_if_needed
    exit /b 31
)

if "%AUTOPOST_DB_CHECK_ONLY%"=="1" (
    "%VENV_PYTHON%" tools\database_setup.py --check
    set "CHECK_EXIT=!ERRORLEVEL!"
    call :pause_if_needed
    exit /b !CHECK_EXIT!
)

echo [INFO] Neu PostgreSQL chua duoc cai/start, script se dung va KHONG thay doi .env.
echo [INFO] Neu database chua ton tai, ban se duoc hoi mat khau PostgreSQL admin.
echo [INFO] Sau do ban se tao tai khoan ADMIN dau tien cho AutoPost.
echo.
echo AUTH va durable scheduler se duoc bat sau khi DB setup thanh cong.
echo Real publishing van giu OFF.
echo.

"%VENV_PYTHON%" tools\database_setup.py --setup --enable-auth --enable-runtime
set "DB_EXIT=%ERRORLEVEL%"

echo.
if "%DB_EXIT%"=="0" (
    echo ============================================================
    echo  DATABASE SETUP HOAN TAT
    echo ============================================================
    echo.
    echo Ban co the chay Start_AutoPost.bat va dang nhap bang ADMIN vua tao.
    echo PUBLISH_EXECUTION_ENABLED van false, nen app KHONG tu dang bai that.
) else (
    echo ============================================================
    echo  DATABASE SETUP CHUA HOAN TAT
    echo ============================================================
    echo Xem thong bao [BLOCKER]/[ERROR] phia tren.
)

echo.
call :pause_if_needed
exit /b %DB_EXIT%

:pause_if_needed
if not "%AUTOPOST_DB_NO_PAUSE%"=="1" pause
exit /b 0
