@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (
  echo Python 3.11 ili 3.12 nije pronadjen. Instaliraj ga sa https://python.org
  pause
  exit /b 1
)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m maxmobille --doctor
echo.
echo Instalacija je zavrsena. Pokreni pokreni.bat.
pause

