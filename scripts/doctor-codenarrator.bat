@echo off
rem CodeNarrator doctor —— 环境/配置/端口/进程诊断入口
chcp 65001 >nul
setlocal
title CodeNarrator Doctor
cd /d "%~dp0.."

python\python.exe scripts\doctor.py
echo.
pause
