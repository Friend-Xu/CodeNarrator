@echo off
rem CodeNarrator 入口（生产模式）——构建 GUI 并启动后端，单窗口管理
rem 全部编排在 runtime/launcher.py（Job 生命周期 / 端口身份诊断 / 单窗口日志）
chcp 65001 >nul
title CodeNarrator
cd /d "%~dp0"
python\python.exe runtime\launcher.py --build
echo.
pause
