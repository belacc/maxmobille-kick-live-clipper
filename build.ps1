$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python 3.11/3.12 nije pronađen." }
if (-not (Test-Path .venv)) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean MaxMobilleKickClipper.spec
New-Item -ItemType Directory -Force installer\Output | Out-Null
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --distpath installer\Output MaxMobilleKickClipperSetup.spec
Write-Host "Installer: installer\Output\MaxMobilleKickClipper-Setup.exe"

