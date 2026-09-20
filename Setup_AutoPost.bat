@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title AutoPost Pro - Team Setup

echo ============================================================
echo  AutoPost Pro - Team Setup
echo ============================================================
echo.
echo Muc tieu: tao moi truong rieng .venv, cai dependency,
echo tao config local an toan va kiem tra Chrome/AI/Database.
echo.

set "BOOTSTRAP_PYTHON="

for %%V in (3.11 3.10 3.12 3.9) do (
    if not defined BOOTSTRAP_PYTHON (
        for /f "usebackq delims=" %%P in (`py -%%V -c "import sys; print(sys.executable)" 2^>nul`) do (
            set "BOOTSTRAP_PYTHON=%%P"
        )
    )
)

if not defined BOOTSTRAP_PYTHON (
    for %%P in (
        "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python39\python.exe"
        "%ProgramFiles%\Python311\python.exe"
        "%ProgramFiles%\Python310\python.exe"
        "%ProgramFiles%\Python312\python.exe"
        "%ProgramFiles%\Python39\python.exe"
    ) do (
        if not defined BOOTSTRAP_PYTHON if exist "%%~P" set "BOOTSTRAP_PYTHON=%%~P"
    )
)

if not defined BOOTSTRAP_PYTHON (
    for /f "usebackq delims=" %%P in (`python -c "import sys; print(sys.executable)" 2^>nul`) do (
        set "BOOTSTRAP_PYTHON=%%P"
    )
)

if not defined BOOTSTRAP_PYTHON (
    echo [ERROR] Khong tim thay Python.
    echo.
    echo Hay cai Python 3.11 x64 tu python.org, bat tuy chon "Add Python to PATH",
    echo sau do chay lai Setup_AutoPost.bat.
    echo.
    call :pause_if_needed
    exit /b 10
)

echo [INFO] Python bootstrap: !BOOTSTRAP_PYTHON!
"!BOOTSTRAP_PYTHON!" -c "import sys; raise SystemExit(0 if (3,9) <= sys.version_info[:2] < (3,13) else 1)"
if errorlevel 1 (
    echo [ERROR] AutoPost Pro Team Setup ho tro Python 3.9 - 3.12.
    echo Khuyen nghi Python 3.11 x64.
    call :pause_if_needed
    exit /b 11
)

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [1/5] Tao virtual environment .venv...
    "!BOOTSTRAP_PYTHON!" -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Khong tao duoc .venv.
        call :pause_if_needed
        exit /b 12
    )
) else (
    echo.
    echo [1/5] .venv da ton tai, giu nguyen.
)

set "VENV_PYTHON=%CD%\.venv\Scripts\python.exe"
set "REQUIREMENTS_FILE=requirements.txt"
if exist "requirements.lock.txt" set "REQUIREMENTS_FILE=requirements.lock.txt"

echo.
echo [2/5] Cap nhat pip/setuptools/wheel...
"%VENV_PYTHON%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (
    echo [ERROR] Khong cap nhat duoc pip. Kiem tra ket noi Internet.
    call :pause_if_needed
    exit /b 13
)

echo.
echo [3/5] Cai dat dependency cua AutoPost Pro...
echo [INFO] Dependency file: %REQUIREMENTS_FILE%
"%VENV_PYTHON%" -m pip install -r "%REQUIREMENTS_FILE%"
if errorlevel 1 (
    echo [ERROR] Cai dependency that bai. Kiem tra Internet va requirements.txt.
    call :pause_if_needed
    exit /b 14
)

echo.
echo [4/5] Kiem tra xung dot dependency...
"%VENV_PYTHON%" -m pip check
if errorlevel 1 (
    echo [ERROR] pip check phat hien dependency khong tuong thich.
    call :pause_if_needed
    exit /b 15
)

echo.
echo [5/5] Chuan bi config local va kiem tra moi truong...
"%VENV_PYTHON%" tools\team_environment.py --prepare
set "CHECK_EXIT=%ERRORLEVEL%"

echo.
if "%CHECK_EXIT%"=="0" (
    echo ============================================================
    echo  SETUP HOAN TAT
    echo ============================================================
    echo.
    echo Tiep theo:
    echo   1. Chay Start_AutoPost.bat
    echo   2. Nhap Gemini API key trong Settings neu chua co
    echo   3. Tao browser profile rieng va tu dang nhap cac nen tang
    echo   4. Neu can test full persistent/RBAC: cai PostgreSQL roi chay Setup_Database.bat
    echo.
    echo PostgreSQL va publishing worker mac dinh van OFF de an toan.
    echo Thanh vien co the test UI/AI/legacy automation truoc.
) else (
    echo ============================================================
    echo  SETUP DA CAI DEPENDENCY NHUNG CON BLOCKER
    echo ============================================================
    echo Xem thong bao [BLOCKERS] phia tren roi xu ly truoc khi Start.
)

echo.
call :pause_if_needed
exit /b %CHECK_EXIT%

:pause_if_needed
if not "%AUTOPOST_SETUP_NO_PAUSE%"=="1" pause
exit /b 0
