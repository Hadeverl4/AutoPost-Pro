@echo off
title Build AutoPost Pro EXE
echo Dang kiem tra PyInstaller...
py -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Chua co PyInstaller, dang cai dat...
    py -m pip install pyinstaller
) else (
    echo PyInstaller da san sang, bo qua buoc cai dat.
)

echo Dang bien dich AutoPost Pro theo file cau hinh .spec...
py -m PyInstaller AutoPost_Pro.spec --noconfirm

echo.
echo ==============================================
echo XAY DUNG HOAN TAT!
echo File chay cua ban nam trong thu muc 'dist/AutoPost_Pro/AutoPost_Pro.exe'
echo ==============================================
pause
