@echo off
setlocal
pushd "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Missing project Python virtual environment.
    popd
    exit /b 2
)
set "AUTOPOST_NATIVE_PREVIEW=1"
set "AUTOPOST_CENTRAL_ACCOUNTS_ENABLED=1"
set "AUTOPOST_NATIVE_CLOUD_LOGIN_ENABLED=0"
set "AUTOPOST_DATA_DIR=%CD%\scratch\native-central-preview"
echo [NATIVE QA] Opening isolated read-only AutoPost Pro Preview.
echo [NATIVE QA] Only the Internet account login bridge is enabled.
echo [NATIVE QA] Publishing worker/execution stays OFF.
".venv\Scripts\python.exe" -m desktop_native
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" (
    echo [NATIVE QA] Preview ended with error %RESULT%.
    pause
)
endlocal & exit /b %RESULT%
