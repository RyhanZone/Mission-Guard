# Optional PyInstaller packaging script for MissionGuard (Windows)
# Run from the project root after activating .venv:
#   .\packaging\build_exe.ps1

$ErrorActionPreference = "Stop"

.\.venv\Scripts\pip.exe install pyinstaller

.\.venv\Scripts\pyinstaller.exe `
  --noconfirm `
  --windowed `
  --name MissionGuard `
  --add-data "extension;extension" `
  missionguard\app.py

Write-Host "Build complete: dist\MissionGuard\MissionGuard.exe"
