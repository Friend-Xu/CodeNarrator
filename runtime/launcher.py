"""CodeNarrator Runtime Supervisor —— 本地运行时入口（runtime-launcher-v1，v0.2 Runtime Boundary）。

冻结契约：
- 端口固定 8000（backend）/ 8006（frontend，vite strictPort）
- 端口被占 → 身份诊断：自有实例复用（health check 200）/ 外部进程报错退出（不换端口、不 kill）
- Job Object（KILL_ON_JOB_CLOSE）+ launcher 自身入 Job：Ctrl+C / 点 X / 崩溃 → 全部结束
- 任一服务退出 → teardown 全部（避免"页面还开着但所有操作失败"的半死状态）
- 单窗口日志：前缀 [backend] / [frontend] / [launcher] 合并输出（唯一观察入口）
- 禁止：自动安装依赖 / kill 外部进程 / 修改配置 / 修复 workspace

Launcher 只管理自己启动的进程；复用实例不在 Job 内，不受 launcher 生命周期影响。
"""

import argparse
import ctypes
import os
import subprocess
import sys
import threading
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import bootstrap  # noqa: E402

BACKEND_URL = f"http://127.0.0.1:{bootstrap.BACKEND_PORT}"
FRONTEND_URL = f"http://127.0.0.1:{bootstrap.FRONTEND_PORT}"


# ---------------------------------------------------------------- Job Object

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint64) for n in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateJobObjectW.restype = wintypes.HANDLE
_kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_kernel32.QueryInformationJobObject.restype = wintypes.BOOL
_kernel32.SetInformationJobObject.restype = wintypes.BOOL
_kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
_kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def _create_job() -> int:
    job = _kernel32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    ret_len = wintypes.DWORD()
    if not _kernel32.QueryInformationJobObject(
            job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(ret_len)):
        _kernel32.CloseHandle(job)
        raise ctypes.WinError(ctypes.get_last_error())
    info.BasicLimitInformation.LimitFlags |= JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not _kernel32.SetInformationJobObject(
            job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info), ctypes.sizeof(info)):
        _kernel32.CloseHandle(job)
        raise ctypes.WinError(ctypes.get_last_error())
    return job


def _assign_pid(job: int, pid: int) -> None:
    handle = _kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not _kernel32.AssignProcessToJobObject(job, handle):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        _kernel32.CloseHandle(handle)


# ---------------------------------------------------------------- log

def log(tag: str, msg: str) -> None:
    print(f"[{tag}] {msg}", flush=True)


# ---------------------------------------------------------------- subprocess

def _spawn(name: str, cmd: list[str], env_extra: dict, cwd: Path = ROOT) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = "."
    env["PYTHONUTF8"] = "1"
    env["LANG"] = "zh_CN.UTF-8"
    env.update(env_extra)
    log(name, f"启动: {' '.join(cmd)}（cwd: {cwd.name}）")
    proc = subprocess.Popen(
        cmd, cwd=cwd, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
        # 服务进程无窗口需求（日志走管道）。不设此标志时，若 launcher 从
        # 无控制台环境启动（git bash / IDE 终端），Windows 会给每个子进程
        # 分配新控制台窗口——表现为"再次弹出另一个终端"。
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    bootstrap.write_pid(name, proc.pid)
    _assign_pid(_JOB, proc.pid)
    return proc


def _pump(proc: subprocess.Popen, tag: str) -> None:
    assert proc.stdout is not None
    for line in proc.stdout:
        print(f"[{tag}] {line}", end="", flush=True)


# ---------------------------------------------------------------- health

def _http_ok(urls: list[str]) -> bool:
    """双栈探测：vite 可能只绑定 [::1]（IPv6），需分别尝试。"""
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            continue
    return False


BACKEND_HEALTH_URLS = [f"{BACKEND_URL}/api/script/workspace"]
FRONTEND_HEALTH_URLS = ["http://127.0.0.1:8006/", "http://[::1]:8006/"]


def _wait_health(urls: list[str], name: str, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _http_ok(urls):
            log(name, f"health OK —— {urls[0]}")
            return True
        time.sleep(0.5)
    return False


# ---------------------------------------------------------------- decide

def _decide(port: int, is_ours) -> str:
    """端口决策：start（空闲）/ reuse（自有实例）/ block（外部占用）。"""
    pid = bootstrap.port_pid(port)
    if pid is None:
        return "start"
    cmdline = bootstrap.process_commandline(pid)
    if cmdline and is_ours(cmdline):
        return "reuse"
    return "block"


def _reuse_or_fail(port: int, url: str, urls: list[str], name: str) -> bool:
    """复用分支：身份命中后验证 health；失败（半死实例）→ 报错退出。"""
    pid = bootstrap.port_pid(port)
    if not _wait_health(urls, f"{name} 复用", 8.0):
        owner = bootstrap.process_name(pid) if pid else "?"
        log("launcher", f"{name} 端口 :{port} 有进程（PID {pid}，{owner}）但 health 无响应——请手动处理后重试")
        return False
    return True


# ---------------------------------------------------------------- main

def _main() -> int:
    global _JOB
    parser = argparse.ArgumentParser(description="CodeNarrator Runtime Supervisor")
    parser.add_argument("--build", action="store_true",
                        help="生产模式：先构建 GUI，仅启动后端（dist 静态服务，:8000）")
    args = parser.parse_args()

    log("launcher", f"CodeNarrator Runtime —— {ROOT}")
    log("launcher", "preflight（doctor --preflight）...")
    preflight = subprocess.run(
        [str(bootstrap.python_executable()), "scripts/doctor.py", "--preflight"],
        cwd=ROOT, text=True, encoding="utf-8", errors="replace",
    )
    if preflight.returncode != 0:
        log("launcher", "preflight 未通过——修复上述问题后重试。")
        return 1
    log("launcher", "preflight OK")

    _JOB = _create_job()
    _assign_pid(_JOB, os.getpid())
    log("launcher", "Job Object 就绪（KILL_ON_JOB_CLOSE：launcher 退出即清理全部子进程）")

    procs: dict[str, subprocess.Popen] = {}

    if args.build:
        if not _run_build():
            return 1
        if not _backend_proc(procs):
            return 1
        # uvicorn 绑定 127.0.0.1（IPv4 only）——浏览器 URL 必须用 127.0.0.1：
        # localhost 会被解析为 ::1（IPv6）导致 ERR_CONNECTION_REFUSED
        browser_url = f"http://127.0.0.1:{bootstrap.BACKEND_PORT}"
    else:
        if not _backend_proc(procs):
            return 1
        frontend = _decide(bootstrap.FRONTEND_PORT, bootstrap.is_frontend_commandline)
        if frontend == "block":
            _blocked(bootstrap.FRONTEND_PORT, "frontend")
            return 1
        if frontend == "reuse":
            log("launcher", f":{bootstrap.FRONTEND_PORT} 已有 CodeNarrator 实例，复用")
            if not _reuse_or_fail(bootstrap.FRONTEND_PORT, FRONTEND_URL,
                                  FRONTEND_HEALTH_URLS, "frontend"):
                return 1
        else:
            procs["frontend"] = _spawn("frontend",
                ["cmd.exe", "/c", "npm", "run", "dev"],
                {"VITE_BACKEND": BACKEND_URL},
                cwd=ROOT / "GUI")
        browser_url = FRONTEND_URL.replace("127.0.0.1", "localhost")

    if not procs:
        log("launcher", "全部服务已在运行——打开浏览器。")
        _open_browser(browser_url)
        return 0

    for name, proc in procs.items():
        threading.Thread(target=_pump, args=(proc, name), daemon=True).start()

    if "backend" in procs:
        _wait_health(BACKEND_HEALTH_URLS, "backend", 20.0)
    if "frontend" in procs:
        _wait_health(FRONTEND_HEALTH_URLS, "frontend", 40.0)
    log("launcher", f"就绪 —— 浏览器打开 {browser_url}")
    _open_browser(browser_url)

    exit_event = threading.Event()
    results: dict[str, int] = {}

    def _watch(name: str, proc: subprocess.Popen) -> None:
        rc = proc.wait()
        results[name] = rc
        log("launcher", f"{name} 退出（rc={rc}）")
        exit_event.set()

    for name, proc in procs.items():
        threading.Thread(target=_watch, args=(name, proc), daemon=True).start()

    try:
        exit_event.wait()
    except KeyboardInterrupt:
        log("launcher", "收到终止信号，正在关闭服务...")

    _teardown(procs, results)
    return 0 if not results or all(rc == 0 for rc in results.values()) else 1


def _blocked(port: int, name: str) -> None:
    pid = bootstrap.port_pid(port)
    owner = bootstrap.process_name(pid) if pid else "?"
    log("launcher", f"启动失败：端口 :{port} 被外部进程占用")
    log("launcher", f"  PID: {pid}")
    log("launcher", f"  Process: {owner}")
    log("launcher", f"  请关闭占用程序后重试（不会自动换端口 / 不会自动 kill）")


def _run_build() -> bool:
    """生产模式前置：构建 GUI（输出直接显示在 launcher 窗口）。"""
    log("launcher", "构建 GUI（npm run build，约 7 秒）...")
    r = subprocess.run(
        ["cmd.exe", "/c", "npm", "run", "build"],
        cwd=ROOT / "GUI",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if r.returncode != 0:
        log("launcher", f"GUI 构建失败（rc={r.returncode}）——检查 node / npm 后重试。")
        return False
    log("launcher", "GUI 构建完成（dist 由后端 :8000 静态服务）")
    return True


def _backend_proc(procs: dict[str, subprocess.Popen]) -> bool:
    """backend 端口决策 + 启动/复用。返回 False = 阻断退出。"""
    backend = _decide(bootstrap.BACKEND_PORT, bootstrap.is_backend_commandline)
    if backend == "block":
        _blocked(bootstrap.BACKEND_PORT, "backend")
        return False
    if backend == "reuse":
        log("launcher", f":{bootstrap.BACKEND_PORT} 已有 CodeNarrator 实例，复用")
        return _reuse_or_fail(bootstrap.BACKEND_PORT, BACKEND_URL,
                              BACKEND_HEALTH_URLS, "backend")
    procs["backend"] = _spawn("backend",
        [str(bootstrap.python_executable()), "src/ui/server.py"],
        {"CODENARRATOR_PORT": str(bootstrap.BACKEND_PORT)})
    return True


def _teardown(procs: dict[str, subprocess.Popen], results: dict[str, int]) -> None:
    """任一退出 → 全部结束（Job 兜底，此处显式终止自己启动的进程）。"""
    for name, proc in procs.items():
        if name in results:
            continue
        if proc.poll() is None:
            log("launcher", f"正在关闭 {name}...")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                log("launcher", f"{name} 未在 5s 内退出（Job 兜底清理）")
    for name in procs:
        bootstrap.remove_pid(name)
    log("launcher", "all services stopped")


def _open_browser(url: str) -> None:
    try:
        os.startfile(url)
    except OSError:
        log("launcher", f"浏览器自动打开失败，请手动访问 {url}")


if __name__ == "__main__":
    _JOB = None  # type: ignore[assignment]
    try:
        sys.exit(_main())
    except KeyboardInterrupt:
        # Ctrl+C 在 _main 内已处理；兜底直接退出（Job 清理全部）
        print("\n[launcher] 已停止", flush=True)
        sys.exit(0)
