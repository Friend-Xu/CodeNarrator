"""前端第三方资源本地化 — 下载到 workspace/assets/vendor/。

录屏渲染（Playwright）依赖 GSAP/ECharts/highlight.js，全部走 CDN 时
网络抖动会导致画面空白。首次生成章节时下载到本地，缺失时回退 CDN。
每个文件独立选择来源：本地就绪用相对路径，否则 CDN。
"""

import shutil
import urllib.request
from pathlib import Path

VENDOR_FILES = {
    "highlight.min.css":
        "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/styles/github-dark.min.css",
    "highlight.min.js":
        "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.11.1/highlight.min.js",
    "echarts.min.js":
        "https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js",
    "gsap.min.js":
        "https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js",
}

# 章节 HTML 到 vendor 目录的相对路径（workspace/chapters/ch_XX/index.html）
REL_PREFIX = "../../assets/vendor/"

# 各文件的 CDN 回退地址（与 VENDOR_FILES 相同，独立保留以明确语义）
CDN_FALLBACK = dict(VENDOR_FILES)


def vendor_dir(workspace_dir) -> Path:
    return Path(workspace_dir) / "assets" / "vendor"


def _file_ready(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 1000


def _download(url: str, target: Path) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=8) as resp, \
                open(target, "wb") as f:
            shutil.copyfileobj(resp, f)
        return True
    except Exception as e:
        print(f"  Vendor download failed for {target.name}: {e}")
        return False


def ensure_vendor(workspace_dir) -> bool:
    """确保 vendor 资源存在，缺失时下载。全部就绪返回 True。"""
    vd = vendor_dir(workspace_dir)
    vd.mkdir(parents=True, exist_ok=True)
    ok = True
    for name, url in VENDOR_FILES.items():
        target = vd / name
        if _file_ready(target):
            continue
        ok = _download(url, target) and ok
    return ok


def resolve_sources(workspace_dir) -> dict:
    """返回 {name: url/相对路径}。每个文件独立：本地就绪用相对路径，否则 CDN。"""
    vd = vendor_dir(workspace_dir)
    vd.mkdir(parents=True, exist_ok=True)
    srcs = {}
    for name, url in VENDOR_FILES.items():
        target = vd / name
        if _file_ready(target):
            srcs[name] = REL_PREFIX + name
        elif _download(url, target):
            srcs[name] = REL_PREFIX + name
        else:
            srcs[name] = CDN_FALLBACK[name]
    return srcs
