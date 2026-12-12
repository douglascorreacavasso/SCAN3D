@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if defined SCAN3D_PYTHON (
  "%SCAN3D_PYTHON%" "%~dp0iniciar_scan3d.py" %*
) else if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0iniciar_scan3d.py" %*
) else (
  python "%~dp0iniciar_scan3d.py" %*
)
exit /b %errorlevel%
