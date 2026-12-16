@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" tools\mapgen\forge.py --preview
if errorlevel 1 (
  echo Check Python and install dependencies with python -m pip install -r requirements-preview.txt
  pause
)
endlocal
