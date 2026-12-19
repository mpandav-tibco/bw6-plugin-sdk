"""HTTP handler and routes for the designer web UI."""
from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

from .. import output
from .catalog import detected_bw_home, reference_markdown, template_catalog
from .documents import (
    _remember_document,
    _render_model,
    descriptor_state,
    plan_text,
    validate_text,
)
from .files import project_tree, read_project_file, write_project_file
from .jobs import job_state, start_job
from .preview import preview_structure

STATIC = Path(__file__).parent / "static"


def make_handler(root: Path):
    class Handler(BaseHTTPRequestHandler):
        descriptor = root

        def log_message(self, *args):  # quiet server
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json")

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/state":
                return self._json(descriptor_state(self.descriptor))
            if path == "/api/config":
                return self._json({"ok": True, "bwHome": detected_bw_home()})
            if path == "/api/schema":
                from ..descriptor_schema import descriptor_schema
                return self._json({"ok": True, "schema": descriptor_schema()})
            if path == "/api/files":
                root = self.descriptor.parent
                return self._json({"ok": True, "root": str(root), "files": project_tree(root)})
            if path == "/api/file":
                query = parse_qs(urlparse(self.path).query)
                return self._json(read_project_file(self.descriptor.parent, (query.get("path") or [""])[0]))
            if path == "/api/templates":
                return self._json({"ok": True, "templates": template_catalog()})
            if path == "/api/reference":
                return self._json({"ok": True, "markdown": reference_markdown()})
            if path == "/api/job":
                return self._json(job_state())
            name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
            file = (STATIC / name).resolve()
            if name.startswith(".") or not file.is_relative_to(STATIC.resolve()) or not file.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = {"html": "text/html", "js": "application/javascript", "css": "text/css"}.get(
                file.suffix.lstrip("."), "application/octet-stream")
            self._send(200, file.read_bytes(), ctype)

        def _origin_allowed(self) -> bool:
            """Reject cross-origin browser POSTs (CSRF against localhost)."""
            origin = self.headers.get("Origin")
            if not origin:
                return True  # non-browser client (curl, tests, MCP)
            host = self.headers.get("Host") or ""
            return origin in {f"http://{host}", f"https://{host}"}

        def do_POST(self):
            # Drain the request body (bounded by Content-Length, as
            # before) before rejecting cross-origin POSTs: closing the
            # connection with the body unread can discard the 403
            # response on Windows (client sees ConnectionAbortedError).
            # JSON parsing stays after the origin check, so the 403
            # status/body and precedence over 400 are unchanged.
            origin_allowed = self._origin_allowed()
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                if not origin_allowed:
                    return self._json(
                        {"ok": False, "error": "cross-origin request rejected"}, 403)
                raise
            raw_body = self.rfile.read(length) if length > 0 else b""
            if not origin_allowed:
                return self._json({"ok": False, "error": "cross-origin request rejected"}, 403)
            try:
                payload = json.loads(raw_body or b"{}")
            except json.JSONDecodeError:
                return self._json({"ok": False, "error": "invalid JSON body"}, 400)
            path = self.path.split("?")[0]
            if path == "/api/render":
                model = payload.get("model")
                if not isinstance(model, dict):
                    return self._json({"ok": False, "error": "model must be an object"}, 400)
                text = _render_model(self.descriptor, model)
                ok, error = validate_text(text, self.descriptor.parent)
                return self._json({"ok": ok, "error": error, "yaml": text,
                                   "preview": preview_structure(model)})
            if path == "/api/validate":
                ok, error = validate_text(str(payload.get("yaml") or ""), self.descriptor.parent)
                return self._json({"ok": ok, "error": error})
            if path == "/api/parse":
                text = str(payload.get("yaml") or "")
                ok, error = validate_text(text, self.descriptor.parent)
                if not ok:
                    return self._json({"ok": False, "error": error})
                _remember_document(self.descriptor, text)
                return self._json({"ok": True, "model": yaml.safe_load(text) or {}})
            if path == "/api/plan":
                model = payload.get("model")
                if not isinstance(model, dict):
                    return self._json({"ok": False, "error": "model must be an object"}, 400)
                try:
                    return self._json({"ok": True, "plan": plan_text(model, self.descriptor.parent)})
                except Exception as e:  # noqa: BLE001 - HTTP request boundary: plan failures are returned to the UI
                    return self._json({"ok": False, "error": f"{type(e).__name__}: {e}"})
            if path == "/api/file":
                out = write_project_file(self.descriptor.parent,
                                         str(payload.get("path") or ""),
                                         str(payload.get("content") or ""))
                return self._json(out, 200 if out["ok"] else 422)
            if path == "/api/run":
                return self._json(start_job(str(payload.get("action") or ""),
                                            self.descriptor,
                                            str(payload.get("out") or "build"),
                                            payload.get("bwHome") or None))
            if path == "/api/save":
                text = str(payload.get("yaml") or "")
                ok, error = validate_text(text, self.descriptor.parent)
                if not ok:
                    return self._json({"ok": False, "error": error}, 422)
                self.descriptor.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.descriptor.with_suffix(self.descriptor.suffix + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(self.descriptor)
                _remember_document(self.descriptor, text)
                return self._json({"ok": True, "path": str(self.descriptor)})
            return self._json({"ok": False, "error": "unknown endpoint"}, 404)

    return Handler


def serve(descriptor: str | Path, host: str = "127.0.0.1", port: int = 8765,
          open_browser: bool = True) -> None:
    from . import server
    root = Path(descriptor).expanduser().resolve()
    httpd = server.ThreadingHTTPServer((host, port), make_handler(root))
    url = f"http://{host}:{httpd.server_address[1]}/"
    output.info(f"designer: {url}  (editing {root})")
    if open_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        output.plain("\n[palettekit] designer stopped")
    finally:
        httpd.server_close()
