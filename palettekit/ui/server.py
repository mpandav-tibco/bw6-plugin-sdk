"""Local web UI for designing palette descriptors.

The YAML file stays the source of truth: the browser edits a JSON view of the
same document, and every save is validated with the real descriptor parser
before it is written.
"""
from __future__ import annotations

import atexit
import json
import shutil
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

from ..descriptor import load

STATIC = Path(__file__).parent / "static"

_WORKSPACE: dict = {"root": None}


def _cleanup_workspace() -> None:
    root = _WORKSPACE.get("root")
    if root:
        shutil.rmtree(root, ignore_errors=True)
    _WORKSPACE["root"] = None


atexit.register(_cleanup_workspace)

TEXT_EXTENSIONS = {".java", ".xml", ".properties", ".txt", ".md", ".yaml", ".yml", ".json",
                   ".xsd", ".xslt", ".ecore", ".genmodel", ".MF", ".html", ".js", ".css", ".sh"}


def generate_workspace(model: dict) -> Path:
    """Render the Eclipse projects for a descriptor model into a temp dir."""
    from ..generator import render
    from ..sdk_generator import generate as generate_sdk
    from ..sharedresource_generator import generate_shared_resources

    _cleanup_workspace()
    root = Path(tempfile.mkdtemp(prefix="palettekit-ui-ws-"))
    _WORKSPACE["root"] = root
    desc = root / "palette.yaml"
    desc.write_text(dump_model(model), encoding="utf-8")
    descriptor = load(desc)
    out = root / "workspace"
    if len(descriptor.activities) > 1:
        generate_sdk(descriptor, out, root / ".work" / "staging")
    else:
        render(descriptor, out)
    if descriptor.shared_resources:
        generate_shared_resources(descriptor, out)
    return out


def workspace_tree(root: Path, limit: int = 3000) -> list[dict]:
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        files.append({"path": str(path.relative_to(root)), "size": path.stat().st_size})
        if len(files) >= limit:
            break
    return files


def read_workspace_file(rel: str) -> dict:
    root = _WORKSPACE.get("root")
    if not root:
        return {"ok": False, "error": "no workspace generated"}
    base = Path(root) / "workspace"
    path = (base / rel).resolve()
    if not path.is_relative_to(base.resolve()) or not path.is_file():
        return {"ok": False, "error": "file not found"}
    if path.suffix not in TEXT_EXTENSIONS and path.name != "MANIFEST.MF":
        return {"ok": False, "error": "binary file"}
    if path.stat().st_size > 512 * 1024:
        return {"ok": False, "error": "file too large"}
    return {"ok": True, "path": rel, "content": path.read_text(encoding="utf-8", errors="replace")}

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
            if path == "/api/workspace/file":
                query = parse_qs(urlparse(self.path).query)
                return self._json(read_workspace_file((query.get("path") or [""])[0]))
            name = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
            file = (STATIC / name).resolve()
            if name.startswith(".") or not file.is_relative_to(STATIC.resolve()) or not file.is_file():
                return self._send(404, b"not found", "text/plain")
            ctype = {"html": "text/html", "js": "application/javascript", "css": "text/css"}.get(
                file.suffix.lstrip("."), "application/octet-stream")
            self._send(200, file.read_bytes(), ctype)

        def do_POST(self):  # noqa: N802 - http.server API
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
            if path == "/api/workspace":
                model = payload.get("model")
                if not isinstance(model, dict):
                    return self._json({"ok": False, "error": "model must be an object"}, 400)
                try:
                    out = generate_workspace(model)
                except Exception as e:  # noqa: BLE001 - surfaced to the UI
                    return self._json({"ok": False, "error": str(e)})
                return self._json({"ok": True, "root": str(out), "files": workspace_tree(out)})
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
