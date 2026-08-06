@echo off
rem CodeNarrator 入口 —— 只做一件事：进入 Runtime Supervisor（runtime/launcher.py）
chcp 65001 >nul
title CodeNarrator
cd /d "%~dp0.."
python\python.exe runtime\launcher.py
echo.
pause
