"""CodeNarrator Bootstrap Layer —— 启动检查与身份检测库（薄，不执行业务逻辑）。

职责：
- 配置加载（只报键状态，绝不输出密钥值）
- PID 文件读写与存活检测
- 进程命令行身份识别（PowerShell Get-CimInstance，无 psutil）
- 端口占用者解析（netstat，精确匹配 + LISTENING）

原则：只读检测 + 文件写入 .runtime/；不安装依赖、不 kill 进程、不改 workspace。
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / ".codenarrator" / "config.json"
RUNTIME_DIR = REPO_ROOT / ".runtime"
BACKEND_PORT = 8000
FRONTEND_PORT = 8006

# 身份特征：占用 8000/8006 的进程是否属于 CodeNarrator
# 注意：不能用裸 "codenarrator"——进程命令行可能含项目路径（误判外部 python 进程）
BACKEND_MARKERS = ("src\\ui\\server.py", "src/ui/server.py", "src.ui.server")
FRONTEND_MARKERS = ("vite", "npm run dev", "npm\\run\\dev")
# 前端身份：strictPort 配置化后命令行不再带 --port；端口本身已限定范围，
# 8006 + vite/npm dev 进程几乎只可能是本项目


# ---------------------------------------------------------------- config

def load_config() -> dict:
    """读 .codenarrator/config.json；不存在/损坏 → 返回 {}。"""
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def secret_keys(config: dict) -> list[str]:
    """密钥类键名（值绝不外泄，只返回存在性与非空状态）。"""
    return ["deepseek_api_key", "anthropic_api_key"]


def config_report(config: dict) -> list[dict]:
    """配置检查报告：provider 就绪 + 密钥存在性（不含值）。
    warn=True = 缺失但不阻断（非当前 provider 的密钥）。"""
    rows = []
    provider = config.get("llm_provider") or ""
    for k in secret_keys(config):
        configured = bool(config.get(k))
        is_active = k == f"{provider}_api_key" and provider in ("deepseek", "anthropic")
        rows.append({
            "name": k,
            "ok": configured,
            "warn": bool(configured) is False and not is_active,
            "detail": "configured" if configured else "missing",
        })
    if provider not in ("deepseek", "anthropic"):
        rows.insert(0, {
            "name": "LLM Provider",
            "ok": False,
            "warn": False,
            "detail": f"llm_provider={provider or '未设置'}（应为 deepseek 或 anthropic）",
        })
    return rows


# ---------------------------------------------------------------- pid

def pid_file(name: str) -> Path:
    return RUNTIME_DIR / f"{name}.pid"


def read_pid(name: str) -> int | None:
    p = pid_file(name)
    if not p.exists():
        return None
    try:
        return int(p.read_text(encoding="utf-8").strip())
    except (ValueError, OSError):
        return None


def write_pid(name: str, pid: int) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    pid_file(name).write_text(str(pid), encoding="utf-8")


def remove_pid(name: str) -> None:
    try:
        pid_file(name).unlink()
    except FileNotFoundError:
        pass


def pid_alive(pid: int) -> bool:
    """tasklist 查询进程存活（os.kill(pid,0) 在 Windows 对已退出进程抛 SystemError）。"""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=10,
        ).stdout
        return str(pid) in out
    except (subprocess.SubprocessError, OSError):
        return False


# ---------------------------------------------------------------- identity

def process_commandline(pid: int) -> str:
    """进程命令行（无 psutil，走 PowerShell Get-CimInstance）。失败 → ""。"""
    ps = (
        "Get-CimInstance Win32_Process -Filter \"ProcessId={0}\" "
        "| Select-Object -ExpandProperty CommandLine"
    ).format(pid)
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=10,
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except (subprocess.SubprocessError, OSError):
        return ""


def is_backend_commandline(cmd: str) -> bool:
    return any(m in cmd.lower() for m in BACKEND_MARKERS)


def is_frontend_commandline(cmd: str) -> bool:
    c = cmd.lower()
    return any(m in c for m in FRONTEND_MARKERS)


# ---------------------------------------------------------------- ports

def port_pid(port: int) -> int | None:
    """LISTENING 且精确绑定该端口的进程 PID；无 → None。
    注意：不加 -p tcp——Windows 上该参数会排除 IPv6（[::1]）监听行，
    漏检会导致 launcher 把被占端口判为空闲。"""
    try:
        out = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=10,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0] != "TCP" or parts[3] != "LISTENING":
            continue
        addr = parts[1]
        if re.search(rf":{port}$", addr):  # 127.0.0.1:8000 / 0.0.0.0:8000 / [::]:8000
            try:
                return int(parts[4])
            except ValueError:
                continue
    return None


def port_report(port: int, is_codenarrator: callable) -> dict:
    """端口占用者报告：空闲 / 属于本应用 / 外部占用者（身份名）。"""
    pid = port_pid(port)
    if pid is None:
        return {"ok": True, "detail": f":{port} 空闲"}
    cmd = process_commandline(pid)
    if cmd and is_codenarrator(cmd):
        return {"ok": True, "detail": f":{port} 已被 CodeNarrator 占用（PID {pid}）"}
    name = process_name(pid)
    return {
        "ok": False,
        "detail": f":{port} 被外部进程占用（PID {pid}，{name}）——请手动停止后重试",
    }


def process_name(pid: int) -> str:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=10,
        ).stdout
        m = re.search(r'"([^"]+\.exe)"', out)
        return m.group(1) if m else "未知进程"
    except (subprocess.SubprocessError, OSError):
        return "未知进程"


# ---------------------------------------------------------------- env

def python_executable() -> Path:
    return REPO_ROOT / "python" / "python.exe"


def check_import(module: str) -> bool:
    """嵌入式 Python 内能否 import（不污染系统）。"""
    code = f"import {module}"
    try:
        r = subprocess.run(
            [str(python_executable()), "-c", code],
            capture_output=True, text=True, encoding="gbk", errors="replace", timeout=30,
        )
        return r.returncode == 0
    except (subprocess.SubprocessError, OSError):
        return False
