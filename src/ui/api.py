"""HTTP API server — embedded in GUI process, serves CLI and Agent requests.

Uses stdlib http.server only — no Flask/FastAPI dependency.
"""

import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

from src.controller import PipelineController


class _APIHandler(BaseHTTPRequestHandler):
    controller: PipelineController = None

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

        if path == "/review":
            return self._json({"steps": ctrl.review_status()})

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

        if path == "/steps/regenerate":
            step = ctrl.regenerate_step(
                body.get("step_id", ""), body.get("reason", "CLI 手动重新生成"))
            if step:
                return self._json({"step": step})
            return self._json({"error": "regenerate failed"}, status=400)

        if path == "/steps/pass":
            ok = ctrl.mark_step_passed(body.get("step_id", ""))
            return self._json({"ok": ok})

        if path == "/steps/update":
            try:
                step = ctrl.update_step_declaration(
                    body.get("step_id", ""),
                    body.get("device", ""),
                    body.get("data", {}),
                    body.get("title", ""),
                )
            except ValueError as e:
                return self._json({"error": str(e)}, status=400)
            if step:
                return self._json({"step": step})
            return self._json({"error": "enriched_scenes.json not found"}, status=400)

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


def create_server(controller: PipelineController, port: int = 18999) -> HTTPServer:
    _APIHandler.controller = controller
    return HTTPServer(("127.0.0.1", port), _APIHandler)


def start_server(controller: PipelineController, port: int = 18999):
    """Start HTTP API server in a background daemon thread."""
    server = create_server(controller, port)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server
