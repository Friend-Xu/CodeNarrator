@echo off
chcp 65001 >nul 2>nul
title CodeNarrator — AI Presentation Studio

set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

echo.
echo ============================================
echo   CodeNarrator — AI Presentation Studio
echo ============================================
echo.

python\python.exe -c "import sys; sys.path.insert(0, '.'); from src.ui import main; main()"

echo.
echo CodeNarrator closed.
pause
