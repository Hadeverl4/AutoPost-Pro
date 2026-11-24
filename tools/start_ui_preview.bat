@echo off
setlocal
pushd "%~dp0.."
echo AutoPost Pro source UI preview - sample data only.
echo Open http://127.0.0.1:8765 in your browser. Ctrl+C stops preview.
".venv\Scripts\python.exe" -u tools\preview_ui.py
popd
endlocal
