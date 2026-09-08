@echo off
title AutoPost Pro Server
echo Dang khoi dong he thong AutoPost Pro...

set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python39\python.exe"
set "PATH=%LOCALAPPDATA%\Programs\Python\Python39;%LOCALAPPDATA%\Programs\Python\Python39\Scripts;%PATH%"
set AUTOPOST_LAUNCH_MODE=bat

if exist "%PYTHON_EXE%" (
    "%PYTHON_EXE%" main.py
) else if exist "C:\Users\jony\AppData\Local\Programs\Python\Python39\python.exe" (
    "C:\Users\jony\AppData\Local\Programs\Python\Python39\python.exe" main.py
) else (
    python main.py
)
pause



