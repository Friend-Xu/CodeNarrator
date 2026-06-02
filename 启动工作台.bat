@echo off
setlocal
cd /d "%~dp0"

echo =======================================
echo   CodeNarrator Workbench
echo =======================================
echo.
echo   GUI:     http://127.0.0.1:18999
echo   CLI:     codenarrator status
echo.
echo =======================================
echo.

python\python.exe -c "import sys;sys.path.insert(0,'.');from src.ui import main;main()"
