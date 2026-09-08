@echo off
title Build AutoPost Pro EXE

set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python39\python.exe"
set "PATH=%LOCALAPPDATA%\Programs\Python\Python39;%LOCALAPPDATA%\Programs\Python\Python39\Scripts;%PATH%"

if not exist "%PYTHON_EXE%" (
    if exist "C:\Users\jony\AppData\Local\Programs\Python\Python39\python.exe" (
        set "PYTHON_EXE=C:\Users\jony\AppData\Local\Programs\Python\Python39\python.exe"
    ) else (
        set "PYTHON_EXE=python"
    )
)

echo Dang kiem tra PyInstaller...
"%PYTHON_EXE%" -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Chua co PyInstaller, dang cai dat...
    "%PYTHON_EXE%" -m pip install pyinstaller
) else (
    echo PyInstaller da san sang, bo qua buoc cai dat.
)

echo Dang bien dich AutoPost Pro theo file cau hinh .spec...
"%PYTHON_EXE%" -m PyInstaller AutoPost_Pro.spec --noconfirm

echo.
echo ==============================================
echo XAY DUNG HOAN TAT!
echo File chay cua ban nam trong thu muc 'dist/AutoPost_Pro/AutoPost_Pro.exe'
echo ==============================================
pause



