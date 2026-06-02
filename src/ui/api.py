"""HTTP API server — embedded in GUI process, serves CLI and Agent requests.

Uses stdlib http.server only — no Flask/FastAPI dependency.
"""

import json
import queue
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from src.controller import PipelineController


class _APIHandler(BaseHTTPRequestHandler):
    controller: PipelineController = None
    event_queues: list[queue.Queue] = []

    def log_message(self, format, *args):
        pass

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length)) if length else {}

    def do_GET(self):
        ctrl = self.controller
        path = self.path.rstrip("/")

        if path == "/status":
            return self._json(ctrl.status().model_dump())

        if path.startswith("/jobs/"):
            job_id = path.split("/")[-1]
            job = ctrl.job_status(job_id)
            return self._json(job.model_dump() if job else {"error": "not found"},
                              status=200 if job else 404)

        if path == "/logs":
            try:
                tail = int(self.path.split("tail=")[-1]) if "tail=" in self.path else 50
            except ValueError:
                tail = 50
            return self._json([e.model_dump() for e in ctrl.logs(tail)])

        if path == "/events":
            return self._sse_stream()

        return self._json({"error": "not found"}, status=404)

    def do_POST(self):
        ctrl = self.controller
        path = self.path.rstrip("/")
        body = self._read_body()

        if path == "/run":
            job_id = ctrl.run(
                input_path=body.get("input_path", ""),
                workspace_dir=body.get("workspace_dir", "workspace"),
                stages=body.get("stages"),
                theme=body.get("theme", "gentleman"),
                mode=body.get("mode", "run"),
            )
            return self._json({"job_id": job_id})

        if path.startswith("/run/"):
            stage = path.split("/")[-1]
            job_id = ctrl.run(
                input_path=body.get("input_path", ""),
                stages=[stage],
                theme=body.get("theme", "gentleman"),
            )
            return self._json({"job_id": job_id})

        if path == "/stop":
            ctrl.stop()
            return self._json({"ok": True})

        if path.startswith("/select/node/"):
            node_id = path.split("/")[-1]
            ctrl.select_node(node_id)
            return self._json({"ok": True})

        if path.startswith("/select/chapter/"):
            chapter_id = path.split("/")[-1]
            ctrl.select_chapter(chapter_id)
            return self._json({"ok": True})

        if path.startswith("/select/step/"):
            step_id = path.split("/")[-1]
            ctrl.select_step(step_id)
            return self._json({"ok": True})

        return self._json({"error": "not found"}, status=404)

    def _sse_stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        q: queue.Queue = queue.Queue()
        self.event_queues.append(q)
        try:
            while True:
                try:
                    data = q.get(timeout=30)
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(": keepalive\n\n".encode("utf-8"))
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.event_queues.remove(q)

    @classmethod
    def broadcast_event(cls, data: str):
        dead = []
        for q in cls.event_queues:
            try:
                q.put_nowait(data)
            except queue.Full:
                dead.append(q)
        for q in dead:
            cls.event_queues.remove(q)


def create_server(controller: PipelineController, port: int = 18999) -> HTTPServer:
    _APIHandler.controller = controller
    return HTTPServer(("127.0.0.1", port), _APIHandler)


def start_server(controller: PipelineController, port: int = 18999):
    """Start HTTP API server in a background daemon thread."""
    server = create_server(controller, port)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server
