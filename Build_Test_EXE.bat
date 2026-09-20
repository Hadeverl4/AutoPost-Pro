@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title AutoPost Pro - Test EXE Build

set "RUNTIME_PYTHON=%CD%\.venv\Scripts\python.exe"
set "BUILD_PYTHON=%CD%\.build-venv\Scripts\python.exe"
set "SPEC_FILE=AutoPost_Pro_Test.spec"

echo ============================================================
echo  AutoPost Pro - Reproducible Test EXE Build
echo ============================================================
echo.

if not exist "%RUNTIME_PYTHON%" (
    echo [ERROR] Chua co .venv. Chay Setup_AutoPost.bat truoc.
    call :pause_if_needed
    exit /b 50
)

if not exist "%BUILD_PYTHON%" (
    echo [ERROR] Chua co .build-venv. Chay Setup_Build_Environment.bat truoc.
    call :pause_if_needed
    exit /b 51
)

"%BUILD_PYTHON%" -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] PyInstaller chua san sang. Chay Setup_Build_Environment.bat.
    call :pause_if_needed
    exit /b 52
)

if not "%AUTOPOST_SKIP_TESTS%"=="1" (
    echo [1/6] Chay full regression tests...
    "%RUNTIME_PYTHON%" -m unittest discover -s tests -v
    if errorlevel 1 (
        echo [ERROR] Regression test failed. Khong tao test build.
        call :pause_if_needed
        exit /b 53
    )
) else (
    echo [1/6] Regression tests skipped by AUTOPOST_SKIP_TESTS=1.
)

echo.
echo [2/6] Compile/import smoke source...
"%RUNTIME_PYTHON%" -m compileall -q core engines main.py tests tools migrations
if errorlevel 1 exit /b 54
"%RUNTIME_PYTHON%" -c "import main; print('SOURCE_IMPORT_OK')"
if errorlevel 1 exit /b 55

for /f "delims=" %%H in ('git rev-parse --short HEAD 2^>nul') do set "GIT_SHA=%%H"
if not defined GIT_SHA set "GIT_SHA=nogit"
set "DIRTY_SUFFIX="
for /f "delims=" %%S in ('git status --porcelain 2^>nul') do set "DIRTY_SUFFIX=-dirty"

echo.
echo [3/6] Dong goi single-file EXE...
if exist "build\test" rmdir /s /q "build\test"
if exist "dist\test" rmdir /s /q "dist\test"
"%BUILD_PYTHON%" -m PyInstaller "%SPEC_FILE%" --noconfirm --clean --workpath "build\test" --distpath "dist\test"
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    call :pause_if_needed
    exit /b 56
)

set "RAW_EXE=%CD%\dist\test\AutoPost_Pro_Test.exe"
if not exist "%RAW_EXE%" (
    echo [ERROR] Build thanh cong nhung khong tim thay EXE output.
    call :pause_if_needed
    exit /b 57
)

if not exist "artifacts\test" mkdir "artifacts\test"
set "ARTIFACT=%CD%\artifacts\test\AutoPost-Pro-Test-!GIT_SHA!!DIRTY_SUFFIX!.exe"
copy /y "%RAW_EXE%" "!ARTIFACT!" >nul
if errorlevel 1 exit /b 58

echo.
echo [4/6] Chay frozen import/resource smoke tren chinh EXE...
set "SMOKE_DIR=%TEMP%\AutoPostProSmoke-!RANDOM!-!RANDOM!"
mkdir "!SMOKE_DIR!" >nul 2>&1
set "AUTOPOST_SMOKE_TEST=1"
set "AUTOPOST_DATA_DIR=!SMOKE_DIR!"
"!ARTIFACT!"
set "SMOKE_EXIT=!ERRORLEVEL!"
set "AUTOPOST_SMOKE_TEST="
set "AUTOPOST_DATA_DIR="
if exist "!SMOKE_DIR!" rmdir /s /q "!SMOKE_DIR!"
if not "!SMOKE_EXIT!"=="0" (
    echo [ERROR] Frozen EXE smoke test failed, exit=!SMOKE_EXIT!.
    call :pause_if_needed
    exit /b 59
)

echo.
echo [5/6] Chay HTTP startup/dashboard smoke tren EXE...
"%RUNTIME_PYTHON%" tools\frozen_http_smoke.py "!ARTIFACT!" --timeout 30
if errorlevel 1 (
    echo [ERROR] Frozen EXE HTTP smoke failed.
    call :pause_if_needed
    exit /b 61
)

echo.
echo [6/6] Tao SHA256 va thong tin artifact...
powershell -NoProfile -Command "$h=(Get-FileHash -Algorithm SHA256 -LiteralPath '!ARTIFACT!').Hash; Set-Content -NoNewline -Encoding ascii -LiteralPath '!ARTIFACT!.sha256.txt' -Value $h; $f=Get-Item -LiteralPath '!ARTIFACT!'; Write-Host ('SHA256=' + $h); Write-Host ('SIZE_MB=' + [math]::Round($f.Length/1MB,2))"
if errorlevel 1 exit /b 60

echo.
echo ============================================================
echo  TEST BUILD HOAN TAT
echo ============================================================
echo Artifact:
echo !ARTIFACT!
echo.
echo Tester KHONG can Python/pip.
echo Chrome van can cho Browser Automation.
echo PostgreSQL van la external dependency cho full persistent/RBAC test.
echo Real publishing execution van theo local config va mac dinh OFF.
echo.
call :pause_if_needed
exit /b 0

:pause_if_needed
if not "%AUTOPOST_BUILD_NO_PAUSE%"=="1" pause
exit /b 0
