@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\adclens.exe" goto install
".venv\Scripts\python.exe" -c "import adclens.lab, waitress" >nul 2>&1
if not errorlevel 1 goto launch
:install
uv sync --locked --inexact
if errorlevel 1 goto failed
:launch
".venv\Scripts\adclens.exe" lab
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not launch ADCLens. Check the message above and see README.md.
pause
exit /b 1
