@echo off
title Build AutoPost Pro EXE
echo Dang cai dat PyInstaller...
py -m pip install pyinstaller

echo Dang bien dich main.py thanh file thuc thi (.exe)...
py -m PyInstaller --name "AutoPost_Pro" --add-data "web;web" --add-data "engines;engines" --icon=NONE main.py

echo.
echo ==============================================
echo XAY DUNG HOAN TAT!
echo File chay cua ban nam trong thu muc 'dist/AutoPost_Pro/AutoPost_Pro.exe'
echo ==============================================
pause
