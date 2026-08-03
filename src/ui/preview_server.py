"""GUI 内静态文件服务 — 用 HTTP 提供 workspace 资源，供 QWebEngineView 预览。

QWebEngineView 直接 setHtml 富集片段时，相对路径（../../assets/vendor/）和
ECharts/GSAP 外部脚本受 file:// 安全限制无法加载；通过 HTTP 服务整个
workspace 目录可完整渲染章节（与 Playwright 录屏同一套资源与效果）。
"""

import threading
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

PORT = 18998


class _StaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class PreviewServer:
    """单例：workspace 变化时重启服务。"""

    def __init__(self, port=PORT):
        self._port = port
        self._server = None
        self._thread = None
        self._workspace = ""

    def ensure(self, workspace_dir: str) -> str:
        """确保服务指向 workspace_dir，返回 base URL（失败返回空串）。"""
        if self._server and self._workspace == workspace_dir:
            return self.base_url()
        self.stop()
        if not workspace_dir:
            return ""
        handler = partial(_StaticHandler, directory=workspace_dir)
        try:
            self._server = HTTPServer(("127.0.0.1", self._port), handler)
        except OSError:
            return ""
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self._workspace = workspace_dir
        return self.base_url()

    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._port}"

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        self._workspace = ""


_preview_server = PreviewServer()


def preview_url(workspace_dir: str) -> str:
    """获取 workspace 的预览 base URL（按需启动静态服务）。"""
    return _preview_server.ensure(workspace_dir)
