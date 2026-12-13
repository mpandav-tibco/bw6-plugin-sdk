"""Local web UI for designing palette descriptors.

The YAML file stays the source of truth: the browser edits a JSON view of the
same document, and every save is validated with the real descriptor parser
before it is written.
"""
from __future__ import annotations

import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

from ..descriptor import load

STATIC = Path(__file__).parent / "static"

TEXT_EXTENSIONS = {".java", ".xml", ".properties", ".txt", ".md", ".yaml", ".yml", ".json",
                   ".xsd", ".xslt", ".ecore", ".genmodel", ".MF", ".html", ".js", ".css", ".sh"}

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".idea", ".mvn", "target"}


def project_tree(root: Path, limit: int = 3000) -> list[dict]:
    files = []
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if not path.is_file():
            continue
        files.append({"path": str(path.relative_to(root)), "size": path.stat().st_size})
        if len(files) >= limit:
            break
    return files


def read_project_file(root: Path, rel: str) -> dict:
    base = root.resolve()
    path = (base / rel).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        return {"ok": False, "error": "file not found"}
    if path.suffix not in TEXT_EXTENSIONS and path.name not in ("MANIFEST.MF", "Makefile"):
        return {"ok": False, "error": "binary file"}
    if path.stat().st_size > 512 * 1024:
        return {"ok": False, "error": "file too large"}
    return {"ok": True, "path": rel, "content": path.read_text(encoding="utf-8", errors="replace")}


def write_project_file(root: Path, rel: str, content: str) -> dict:
    base = root.resolve()
    rel = str(rel or "").strip().lstrip("/")
    path = (base / rel).resolve()
    if not rel or not path.is_relative_to(base):
        return {"ok": False, "error": "invalid path"}
    if path.suffix not in TEXT_EXTENSIONS:
        return {"ok": False, "error": f"unsupported file type: {path.suffix or '(none)'}"}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": str(path.relative_to(base))}


def plan_text(model: dict) -> str:
    import tempfile

    from ..plan import format_plan

    with tempfile.TemporaryDirectory() as td:
        desc = Path(td) / "palette.yaml"
        desc.write_text(dump_model(model), encoding="utf-8")
        return format_plan(load(desc))


def sdk_root() -> Path | None:
    """Locate the SDK checkout for examples/docs, if it is available.

    Works from a source checkout; installed wheels fall back to the built-in
    starter and the offline reference summary.
    """
    env = os.environ.get("PALETTEKIT_SDK_ROOT")
    candidates = [Path(env)] if env else []
    candidates += list(Path(__file__).resolve().parents)
    candidates.append(Path.cwd())
    for candidate in candidates:
        if (candidate / "examples").is_dir() or (candidate / "docs" / "DESCRIPTOR.md").is_file():
            return candidate
    return None


def template_catalog() -> list[dict]:
    items = [{"name": "starter", "path": "(built in)", "yaml": dump_model(STARTER)}]
    root = sdk_root()
    if root is not None:
        for path in sorted((root / "examples").glob("*/palette.yaml")):
            try:
                load(path)  # only offer valid examples
                text = path.read_text(encoding="utf-8")
            except Exception:  # noqa: BLE001 - skip broken examples
                continue
            items.append({"name": path.parent.name, "path": str(path), "yaml": text})
    return items


def detected_bw_home() -> str:
    """Best-effort BW home detection for the UI."""
    for env in ("BW_HOME", "TIBCO_HOME"):
        value = os.environ.get(env)
        if value:
            return value
    root = Path.home() / "tibco_home" / "bw6"
    if root.is_dir():
        versions = sorted(p for p in root.iterdir() if p.is_dir())
        if versions:
            return str(versions[-1])
    return ""


def reference_markdown() -> str:
    root = sdk_root()
    path = root / "docs" / "DESCRIPTOR.md" if root is not None else None
    if path is not None and path.is_file():
        return path.read_text(encoding="utf-8")
    return (
        "Descriptor reference (offline summary)\n\n"
        "Top level: palette, demo, sharedResources[], activities[].\n"
        "Shared-resource field keys: type, control, section, enum, hidden, placeholder, "
        "visibleWhen, enabledWhen, requiredWhen, validation, readOnly, priority, columns, group, "
        "resourceType, resourceFileExtension, resourceViewer, valueMap, moduleProperty.\n"
        "Activities: name, description, kind (sync|async|starter), schema (inline|dynamic), "
        "resource, properties[], input[], output[], fault[].\n"
    )


_JOB: dict = {"running": False, "log": "", "ok": None, "action": None}


def job_state() -> dict:
    return {"running": _JOB["running"], "log": _JOB["log"], "ok": _JOB["ok"],
            "action": _JOB["action"]}


def start_job(action: str, descriptor: Path, out: str, bw_home: str | None) -> dict:
    """Run a CLI pipeline step in the background, capturing its output."""
    import subprocess
    import sys

    if action not in ("generate", "build", "install"):
        return {"ok": False, "error": f"unknown action: {action}"}
    if _JOB["running"]:
        return {"ok": False, "error": "a job is already running"}
    if action in ("build", "install") and not bw_home:
        return {"ok": False, "error": "BW home is required for build/install"}
    argv = [sys.executable, "-c",
            "import sys; from palettekit.cli import main; sys.exit(main(sys.argv[1:]))",
            action, "-d", str(descriptor), "-o", out]
    if bw_home:
        argv += ["--bw-home", bw_home]
    env = dict(os.environ)
    pkg_root = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = pkg_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    def worker() -> None:
        _JOB.update(running=True, log="", ok=None, action=action)
        try:
            proc = subprocess.Popen(argv, cwd=str(descriptor.parent), env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, errors="replace")
            assert proc.stdout is not None
            for line in proc.stdout:
                if len(_JOB["log"]) < 200_000:
                    _JOB["log"] += line
            code = proc.wait()
            _JOB.update(ok=(code == 0), log=_JOB["log"] + f"\n[exit {code}]")
        except Exception as e:  # noqa: BLE001 - surfaced to the UI
            _JOB.update(ok=False, log=_JOB["log"] + f"\n{e}")
        finally:
            _JOB.update(running=False)

    threading.Thread(target=worker, daemon=True).start()
    return {"ok": True, "action": action}

STARTER = {
    "palette": {
        "name": "MyTools",
        "displayName": "My Tools",
        "package": "com.example.bw.mytools",
        "namespace": "http://ns.example.com/bw/palette/mytools",
        "version": "1.0.0",
        "provider": "My Company",
    },
    "sharedResources": [],
    "activities": [
        {
            "name": "Hello",
            "description": "Example synchronous activity",
            "kind": "sync",
            "schema": "inline",
            "input": [{"name": "name", "type": "string"}],
            "output": [{"name": "greeting", "type": "string"}],
        }
    ],
}


def dump_model(model: dict) -> str:
    """Serialize the descriptor model in a stable, readable order."""
    return yaml.safe_dump(model, sort_keys=False, allow_unicode=True,
                          default_flow_style=False, width=100)


def validate_text(text: str) -> tuple[bool, str]:
    """Parse YAML and run the real descriptor validation."""
    import tempfile
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return False, f"YAML error: {e}"
    if not isinstance(data, dict):
        return False, "descriptor must be a YAML mapping"
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(text, encoding="utf-8")
        try:
            load(path)
        except Exception as e:  # noqa: BLE001 - surfaced to the UI
            return False, str(e)
    return True, ""


def _control_for(field: dict) -> str:
    if field.get("resourceType"):
        return "resource reference"
    control = str(field.get("control") or "").lower()
    if control == "keyvalue":
        return "key/value table"
    if field.get("enum"):
        return "combo"
    ftype = str(field.get("type") or "string")
    if ftype in ("boolean", "bool"):
        return "checkbox"
    if ftype in ("int", "integer", "short", "long"):
        return "spinner"
    if ftype == "password":
        return "password"
    if ftype == "file" or control == "file":
        return "file + browse"
    if ftype == "array":
        return "table"
    return "text"


def preview_structure(model: dict) -> dict:
    """Approximate the Studio UI the descriptor would generate."""
    palette = model.get("palette") if isinstance(model.get("palette"), dict) else {}
    preview: dict = {
        "palette": palette.get("displayName") or palette.get("name") or "Palette",
        "sharedResources": [],
        "activities": [],
    }
    for sr in model.get("sharedResources") or []:
        if not isinstance(sr, dict):
            continue
        sections: list[dict] = []
        by_name: dict[str, dict] = {}
        for f in sr.get("fields") or []:
            if not isinstance(f, dict) or f.get("hidden"):
                continue
            sec = str(f.get("section") or "General")
            if sec not in by_name:
                by_name[sec] = {"name": sec, "fields": []}
                sections.append(by_name[sec])
            by_name[sec]["fields"].append({
                "name": str(f.get("name") or ""),
                "label": str(f.get("label") or f.get("name") or ""),
                "type": str(f.get("type") or "string"),
                "control": _control_for(f),
                "default": str(f.get("default") if f.get("default") is not None else ""),
                "enum": [str(v) for v in f.get("enum") or []],
                "moduleProperty": bool(f.get("moduleProperty", True)),
                "optional": bool(f.get("optional")),
                "visibleWhen": f.get("visibleWhen"),
                "enabledWhen": f.get("enabledWhen"),
                "requiredWhen": f.get("requiredWhen"),
                "readOnly": bool(f.get("readOnly")),
                "placeholder": f.get("placeholder"),
                "group": f.get("group"),
            })
        preview["sharedResources"].append({
            "name": sr.get("name"),
            "displayName": sr.get("displayName") or sr.get("name"),
            "sections": sections,
        })
    for act in model.get("activities") or []:
        if not isinstance(act, dict):
            continue
        def _activity_fields(key):
            out = []
            for x in act.get(key) or []:
                if not isinstance(x, dict):
                    continue
                out.append({
                    "name": str(x.get("name") or ""),
                    "type": str(x.get("type") or "string"),
                    "optional": bool(x.get("optional")),
                    "enum": [str(v) for v in x.get("enum") or []],
                    "moduleProperty": bool(x.get("moduleProperty", True)),
                })
            return out

        properties = []
        for x in act.get("properties") or []:
            if not isinstance(x, dict):
                continue
            properties.append({
                "name": str(x.get("name") or ""),
                "label": str(x.get("label") or x.get("name") or ""),
                "type": str(x.get("type") or "string"),
                "tab": str(x.get("tab") or "general"),
                "moduleProperty": bool(x.get("moduleProperty", True)),
            })
        preview["activities"].append({
            "name": act.get("name"),
            "kind": act.get("kind") or "sync",
            "input": _activity_fields("input"),
            "output": _activity_fields("output"),
            "fault": _activity_fields("fault"),
            "properties": properties,
        })
    return preview


def _state(root: Path) -> dict:
    if root.exists():
        text = root.read_text(encoding="utf-8")
        try:
            model = yaml.safe_load(text) or {}
        except yaml.YAMLError as e:
            return {"path": str(root), "yaml": text, "model": {}, "ok": False, "error": f"YAML error: {e}"}
    else:
        model = json.loads(json.dumps(STARTER))
        text = dump_model(model)
    ok, error = validate_text(text)
    return {"path": str(root), "yaml": text, "model": model, "ok": ok, "error": error}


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

        def do_GET(self):  # noqa: N802 - http.server API
            path = self.path.split("?")[0]
            if path == "/api/state":
                return self._json(_state(self.descriptor))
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

        def do_POST(self):  # noqa: N802 - http.server API
            if not self._origin_allowed():
                return self._json({"ok": False, "error": "cross-origin request rejected"}, 403)
            length = int(self.headers.get("Content-Length") or 0)
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._json({"ok": False, "error": "invalid JSON body"}, 400)
            path = self.path.split("?")[0]
            if path == "/api/render":
                model = payload.get("model")
                if not isinstance(model, dict):
                    return self._json({"ok": False, "error": "model must be an object"}, 400)
                text = dump_model(model)
                ok, error = validate_text(text)
                return self._json({"ok": ok, "error": error, "yaml": text,
                                   "preview": preview_structure(model)})
            if path == "/api/validate":
                ok, error = validate_text(str(payload.get("yaml") or ""))
                return self._json({"ok": ok, "error": error})
            if path == "/api/parse":
                text = str(payload.get("yaml") or "")
                ok, error = validate_text(text)
                if not ok:
                    return self._json({"ok": False, "error": error})
                return self._json({"ok": True, "model": yaml.safe_load(text) or {}})
            if path == "/api/plan":
                model = payload.get("model")
                if not isinstance(model, dict):
                    return self._json({"ok": False, "error": "model must be an object"}, 400)
                try:
                    return self._json({"ok": True, "plan": plan_text(model)})
                except Exception as e:  # noqa: BLE001 - surfaced to the UI
                    return self._json({"ok": False, "error": str(e)})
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
                ok, error = validate_text(text)
                if not ok:
                    return self._json({"ok": False, "error": error}, 422)
                self.descriptor.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.descriptor.with_suffix(self.descriptor.suffix + ".tmp")
                tmp.write_text(text, encoding="utf-8")
                tmp.replace(self.descriptor)
                return self._json({"ok": True, "path": str(self.descriptor)})
            return self._json({"ok": False, "error": "unknown endpoint"}, 404)

    return Handler


def serve(descriptor: str | Path, host: str = "127.0.0.1", port: int = 8765,
          open_browser: bool = True) -> None:
    root = Path(descriptor).expanduser().resolve()
    httpd = ThreadingHTTPServer((host, port), make_handler(root))
    url = f"http://{host}:{httpd.server_address[1]}/"
    print(f"[palettekit] designer: {url}  (editing {root})")
    if open_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[palettekit] designer stopped")
    finally:
        httpd.server_close()
