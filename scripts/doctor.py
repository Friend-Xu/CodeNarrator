"""CodeNarrator doctor —— 启动前/故障时诊断 CLI。

用法：
    python/python.exe scripts/doctor.py            # 全量检查
    python/python.exe scripts/doctor.py --preflight  # 快速检查（start 脚本前置）

输出约定：[OK]/[FAIL]/[WARN] + 修复提示。密钥只报 configured/missing，绝不输出值。
退出码：0 = 可启动；1 = 阻断项存在（start 脚本据此拒绝启动）。
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: E402

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str = "", warn: bool = False) -> None:
    CHECKS.append({"name": name, "ok": ok, "detail": detail, "warn": warn})


# ---------------------------------------------------------------- checks

def env_checks() -> None:
    py = bootstrap.python_executable()
    if not py.exists():
        check("嵌入式 Python", False, f"未找到 {py} —— 项目依赖 python/ 嵌入版，不要用系统 Python")
        return
    check("嵌入式 Python", True, py.name)
    for module, label in (("fastapi", "FastAPI"), ("uvicorn", "Uvicorn"), ("pydantic", "Pydantic")):
        if bootstrap.check_import(module):
            check(f"后端依赖 {label}", True)
        else:
            check(f"后端依赖 {label}", False, f"python/{module} 不可 import —— 缺失依赖阻止后端启动")


def config_checks() -> None:
    config = bootstrap.load_config()
    if not config:
        check("配置 config.json", False, ".codenarrator/config.json 缺失或损坏 —— 应用无法启动")
        return
    check("配置 config.json", True, "已加载")
    for row in bootstrap.config_report(config):
        check(row["name"], row["ok"], row["detail"], warn=row.get("warn", False))


def frontend_checks() -> None:
    gui = bootstrap.REPO_ROOT / "GUI"
    if not (gui / "node_modules").exists():
        check("GUI 依赖 node_modules", False, "未安装 —— 在 GUI/ 下执行 npm install")
    else:
        check("GUI 依赖 node_modules", True, "已安装")
        if not (gui / "node_modules" / ".bin" / "vite.cmd").exists():
            check("Vite", False, "node_modules/.bin/vite 缺失 —— npm install 不完整")
        else:
            check("Vite", True, "可执行")
    check("GUI 产物 dist", (gui / "dist").exists(),
          "存在（生产模式：后端 8000 直接服务静态页面）" if (gui / "dist").exists()
          else "未构建（开发模式：需要 vite dev server :8006）", warn=True)


def port_checks() -> None:
    check("端口 :8000", **{k: v for k, v in bootstrap.port_report(
        bootstrap.BACKEND_PORT, bootstrap.is_backend_commandline).items()})
    check("端口 :8006", **{k: v for k, v in bootstrap.port_report(
        bootstrap.FRONTEND_PORT, bootstrap.is_frontend_commandline).items()})


def pid_checks() -> None:
    for name, marker in (("backend", "后端"), ("frontend", "前端")):
        pid = bootstrap.read_pid(name)
        if pid is None:
            check(f"PID 文件 {name}", True, "无残留")
            continue
        if bootstrap.pid_alive(pid):
            cmd = bootstrap.process_commandline(pid)
            ours = cmd and (bootstrap.is_backend_commandline(cmd) or bootstrap.is_frontend_commandline(cmd))
            check(f"PID 文件 {name}", True if ours else False,
                  f"PID {pid} 存活，已识别为 CodeNarrator" if ours
                  else f"PID {pid} 被其他进程复用（陈旧记录，启动时自动覆盖）",
                  warn=True)  # 陈旧 PID 无害：launcher 启动时 write_pid 覆盖
        else:
            check(f"PID 文件 {name}", True, f"PID {pid} 已退出（陈旧，启动时清理）", warn=True)


def workspace_checks() -> None:
    ws = bootstrap.REPO_ROOT / "workspace"
    if ws.exists():
        check("工作区目录", True, "存在", warn=False)
    else:
        check("工作区目录", True, "尚未创建（首次启动时由后端创建）", warn=True)


# ---------------------------------------------------------------- main

def render() -> int:
    fails = [c for c in CHECKS if not c["ok"] and not c["warn"]]
    warns = [c for c in CHECKS if c["warn"]]
    for c in CHECKS:
        if not c["ok"]:
            tag = "[WARN]" if c["warn"] else "[FAIL]"
        elif c["warn"]:
            tag = "[WARN]"
        else:
            tag = "[ OK ]"
        line = f"  {tag} {c['name']}"
        if c["detail"]:
            line += f" —— {c['detail']}"
        print(line)
    print()
    print(f"共 {len(CHECKS)} 项：{len(CHECKS) - len(fails) - len(warns)} 通过，{len(warns)} 警告，{len(fails)} 阻断")
    if fails:
        print("存在阻断项，先修复后再启动。")
        return 1
    print("环境就绪，可以启动。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="CodeNarrator doctor")
    parser.add_argument("--preflight", action="store_true", help="快速检查（启动前置）")
    args = parser.parse_args()

    print(f"CodeNarrator doctor —— {bootstrap.REPO_ROOT}")
    print()
    env_checks()
    config_checks()
    if not args.preflight:
        frontend_checks()
    port_checks()
    pid_checks()
    if not args.preflight:
        workspace_checks()
    print()
    return render()


if __name__ == "__main__":
    sys.exit(main())
