@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Pokreni instaliraj.bat prije prvog pokretanja.
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
python -m maxmobille
if errorlevel 1 pause

