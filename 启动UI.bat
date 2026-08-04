@echo off
setlocal enabledelayedexpansion
title CodeNarrator 工作台
cd /d "%~dp0"

echo ============================================
echo   CodeNarrator · 人机协作创作工作台
echo ============================================
echo.

REM 0. 环境检查
if not exist "python\python.exe" (
    echo [错误] 未找到 python\python.exe（嵌入式 Python 缺失）
    pause
    exit /b 1
)

REM 1. 端口分配：从 8000 起；被残留的 CodeNarrator 进程占用 → 自动清理后继续；
REM    被其他程序占用 → 不误杀，自动换下一端口（8001…8010）。
set PORT=8000
:portloop
netstat -ano | findstr ":%PORT%" | findstr "LISTENING" >nul 2>&1
if errorlevel 1 goto portok

for /f "tokens=5" %%P in ('netstat -ano ^| findstr ":%PORT%" ^| findstr "LISTENING"') do set OCCUPIER=%%P
set LEFTOVER=0
for /f "delims=" %%C in ('wmic process where ProcessId=!OCCUPIER! get CommandLine 2^>nul ^| findstr /i "server.py src.ui.server"') do set LEFTOVER=1
if "!LEFTOVER!"=="1" (
    echo [清理] 端口 %PORT% 被残留的 CodeNarrator 进程（PID !OCCUPIER!）占用，自动清理后继续...
    taskkill /PID !OCCUPIER! /F >nul 2>&1
    timeout /t 1 /nobreak >nul
    goto portok
)
echo [提示] 端口 %PORT% 被其他程序（PID !OCCUPIER!）占用，尝试下一端口...
set /a PORT+=1
if %PORT% gtr 8010 (
    echo [错误] 端口 8000~8010 均被其他程序占用，无法启动。
    echo        可手动指定端口：set CODENARRATOR_PORT=8020 后重新运行。
    pause
    exit /b 1
)
goto portloop
:portok

REM 2. 构建 GUI（每次启动构建验证与产物一致，约 7 秒）
echo [1/2] 构建 GUI...
call npm --prefix GUI run build
if errorlevel 1 (
    echo.
    echo [错误] GUI 构建失败，请检查 node / npm 环境。
    pause
    exit /b 1
)
echo        构建完成。

REM 3. 启动后端服务（独立窗口；关闭 "CodeNarrator Server" 窗口即停止服务）
echo [2/2] 启动后端服务 http://127.0.0.1:%PORT% ...
start "CodeNarrator Server" cmd /k "set CODENARRATOR_PORT=%PORT% && python\python.exe src\ui\server.py"

REM 4. 等待服务就绪（最多 30 秒）
echo        等待服务就绪...
set /a tries=0
:waitloop
curl -s -o nul http://127.0.0.1:%PORT%/api/state
if errorlevel 1 (
    set /a tries+=1
    if !tries! geq 30 (
        echo.
        echo [错误] 30 秒内服务未就绪，请查看 "CodeNarrator Server" 窗口日志。
        pause
        exit /b 1
    )
    timeout /t 1 /nobreak >nul
    goto waitloop
)

REM 5. 打开浏览器
start "" http://127.0.0.1:%PORT%
echo.
echo ============================================
echo   启动完成！已打开 http://127.0.0.1:%PORT%
echo   关闭 "CodeNarrator Server" 窗口即停止服务。
echo   提示：当前为真实模式（默认）；模板演示模式可设置 E2E_TEMPLATE=1。
echo ============================================
echo.
pause
