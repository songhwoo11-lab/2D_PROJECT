@echo off
setlocal
cd /d "%~dp0"

py -3.14 -m PyInstaller --noconfirm --clean 2D_PROJECT.spec
if errorlevel 1 exit /b %errorlevel%

echo Built "dist\Challenging Gunner.exe"
