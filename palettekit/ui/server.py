"""Local web UI for designing palette descriptors.

The YAML file stays the source of truth: the browser edits a JSON view of the
same document, and every save is validated with the real descriptor parser
before it is written.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import parse_qs, urlparse

import yaml

from .. import output
from ..cli_process import spawn_cli
from ..descriptor import alias_value, load

STATIC = Path(__file__).parent / "static"

TEXT_EXTENSIONS = {".java", ".xml", ".properties", ".txt", ".md", ".yaml", ".yml", ".json",
                   ".xsd", ".xslt", ".ecore", ".genmodel", ".MF", ".html", ".js", ".css", ".sh"}

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".idea", ".mvn", "target"}

# Descriptors are YAML documents that are normally a few KB; a cap keeps a
# pathological file from exhausting memory in the designer or the MCP server.
MAX_DESCRIPTOR_BYTES = 1_000_000


def read_descriptor_text(path: Path) -> str:
    """Read descriptor YAML with a size cap (raises ``ValueError`` when too big)."""
    size = path.stat().st_size
    if size > MAX_DESCRIPTOR_BYTES:
        raise ValueError(
            f"descriptor is too large: {size} bytes (limit {MAX_DESCRIPTOR_BYTES})")
    return path.read_text(encoding="utf-8")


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


def _load_from_text(text: str, base_dir: Path | None = None):
    """Load a descriptor from in-memory YAML.

    Relative references in the descriptor (schema files imported with
    ``inputSchema``/``outputSchema``/``faultSchema``, icons, ``ref:``
    entries) resolve against the descriptor file's directory, so when
    ``base_dir`` names an existing directory the temporary copy is written
    there instead of in a bare temp directory.
    """
    import tempfile

    if base_dir is not None and Path(base_dir).is_dir():
        fd, name = tempfile.mkstemp(dir=str(base_dir), suffix=".yaml",
                                    prefix=".palettekit-check-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            return load(name)
        finally:
            with contextlib.suppress(OSError):
                Path(name).unlink()
    with tempfile.TemporaryDirectory() as td:
        desc = Path(td) / "palette.yaml"
        desc.write_text(text, encoding="utf-8")
        return load(desc)


def plan_text(model: dict, base_dir: Path | None = None) -> str:
    from ..plan import format_plan

    return format_plan(_load_from_text(dump_model(model), base_dir))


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
            except Exception as exc:  # noqa: BLE001 - catalog scan boundary: log and skip broken examples
                output.err(f"[palettekit] warning: skipping broken example {path}: "
                           f"{type(exc).__name__}: {exc}")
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
        "Activities: name, description, kind (sync|async|starter|signalin), schema (inline|dynamic), "
        "resource, customTabs[] (name, label), properties[] (tab: general|advanced|<custom tab name>), "
        "input[], output[], fault[], or inputSchema/outputSchema/faultSchema "
        "({file: path.xsd|wsdl, element: RootElement} or {file, message}) "
        "to import fields from an XSD/WSDL file next to palette.yaml.\n"
        "Inheritance: an activity or shared resource may set abstract: true (template only, "
        "never generated) and/or extends: <Name> (single parent of the same kind).\n"
    )


_JOB: dict = {"running": False, "log": "", "ok": None, "action": None}


def job_state() -> dict:
    return {"running": _JOB["running"], "log": _JOB["log"], "ok": _JOB["ok"],
            "action": _JOB["action"]}


def start_job(action: str, descriptor: Path, out: str, bw_home: str | None) -> dict:
    """Run a CLI pipeline step in the background, capturing its output."""
    if action not in ("generate", "build", "install", "test"):
        return {"ok": False, "error": f"unknown action: {action}"}
    if _JOB["running"]:
        return {"ok": False, "error": "a job is already running"}
    if action in ("build", "install") and not bw_home:
        return {"ok": False, "error": "BW home is required for build/install"}
    argv = [action, "-d", str(descriptor), "-o", out]
    if bw_home:
        argv += ["--bw-home", bw_home]

    def worker() -> None:
        _JOB.update(running=True, log="", ok=None, action=action)
        try:
            proc = spawn_cli(argv, descriptor.parent)
            assert proc.stdout is not None
            for line in proc.stdout:
                if len(_JOB["log"]) < 200_000:
                    _JOB["log"] += line
            code = proc.wait()
            _JOB.update(ok=(code == 0), log=_JOB["log"] + f"\n[exit {code}]")
        except Exception as e:  # noqa: BLE001 - job thread boundary: the failure is surfaced in the UI job log
            _JOB.update(ok=False, log=_JOB["log"] + f"\n{type(e).__name__}: {e}")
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


# Round-trip documents are kept per descriptor so form edits can be merged onto
# the user's original YAML (comments, anchors and quoting included) instead of
# re-serializing a fresh tree with PyYAML.
_RT_LOCK = threading.RLock()
_RT_DOCS: dict[str, dict] = {}


def _ruamel_yaml():
    """Return a configured ruamel round-trip YAML instance, or None if absent."""
    try:
        from ruamel.yaml import YAML
    except ImportError:
        return None
    rt = YAML(typ="rt")
    rt.preserve_quotes = True
    rt.allow_unicode = True
    rt.width = 100
    rt.default_flow_style = False
    rt.indent(mapping=2, sequence=4, offset=2)
    return rt


def _doc_key(root: Path) -> str:
    return str(Path(root).expanduser().resolve())


def _remember_document(root: Path, text: str) -> dict:
    """Remember ``text`` as the round-trip source for ``root`` (if it changed)."""
    key = _doc_key(root)
    with _RT_LOCK:
        entry = _RT_DOCS.get(key)
        if entry is not None and entry["source"] == text:
            return entry
        doc = None
        rt = _ruamel_yaml()
        if rt is not None:
            try:
                doc = rt.load(text)
            except Exception as exc:  # noqa: BLE001 - round-trip parse boundary: log it and fall back to the PyYAML path (doc=None)
                output.err(f"[palettekit] warning: could not round-trip parse descriptor text: "
                           f"{type(exc).__name__}: {exc}")
                doc = None
        entry = {"source": text, "doc": doc}
        _RT_DOCS[key] = entry
        return entry


def _document_for(root: Path) -> dict:
    key = _doc_key(root)
    with _RT_LOCK:
        entry = _RT_DOCS.get(key)
    if entry is not None:
        return entry
    root = Path(root)
    if root.exists():
        return _remember_document(root, root.read_text(encoding="utf-8"))
    return _remember_document(root, dump_model(STARTER))


def _dump_rt(document) -> str:
    from io import StringIO

    rt = _ruamel_yaml()
    stream = StringIO()
    assert rt is not None
    rt.dump(document, stream)
    return stream.getvalue()


def _token_like(token, value: str):
    import copy

    out = copy.copy(token)
    out.value = value
    return out


def _split_comment(value: str | None) -> tuple[str | None, str | None]:
    """Split a comment token into (inline part, following lines)."""
    if not value:
        return None, None
    lines = value.splitlines(keepends=True)
    if not lines:
        return None, None
    first = lines[0]
    if first.lstrip().startswith("#"):
        inline = first if first.endswith("\n") else first + "\n"
        rest = "".join(lines[1:])
    else:
        inline = None
        rest = value
    return inline, (rest or None)


def _leading_text(tokens, at_start: bool) -> str:
    text = "".join(token.value for token in tokens)
    if at_start:
        return text.lstrip("\n")
    if not text.startswith("\n"):
        text = "\n" + text
    return text


def _to_rt(value):
    """Convert a plain JSON value into ruamel's round-trip containers."""
    if isinstance(value, dict):
        from ruamel.yaml.comments import CommentedMap

        out = CommentedMap()
        for key, item in value.items():
            out[key] = _to_rt(item)
        return out
    if isinstance(value, list):
        from ruamel.yaml.comments import CommentedSeq

        out = CommentedSeq()
        for item in value:
            out.append(_to_rt(item))
        return out
    return value


def _capture_map_comments(mapping: dict) -> tuple[dict, tuple[str, object] | None]:
    """Detach leading comments from a CommentedMap, keyed by their node."""
    ca = getattr(mapping, "ca", None)
    if ca is None:
        return {}, None
    keys = list(mapping.keys())
    leading: dict = {}
    trailing = None
    if not keys:
        return leading, trailing
    if ca.comment and len(ca.comment) > 1 and ca.comment[1]:
        tokens = ca.comment[1]
        column = getattr(getattr(tokens[0], "start_mark", None), "column", 0) or 0
        leading[keys[0]] = (" " * column + _leading_text(tokens, True), tokens[0])
        ca.comment[1] = None
    for index, key in enumerate(keys):
        entry = ca.items.get(key)
        if not entry or len(entry) < 3 or entry[2] is None:
            continue
        token = entry[2]
        inline, rest = _split_comment(token.value)
        entry[2] = _token_like(token, inline) if inline else None
        if not rest:
            continue
        text = rest if rest.startswith("\n") else "\n" + rest
        if index + 1 < len(keys):
            leading[keys[index + 1]] = (text, token)
        else:
            trailing = (text, token)
    return leading, trailing


def _restore_map_comments(mapping: dict, leading: dict,
                          trailing: tuple[str, object] | None) -> None:
    ca = getattr(mapping, "ca", None)
    if ca is None:
        return
    keys = list(mapping.keys())
    if not keys:
        return
    if ca.comment is None:
        ca.comment = [None, None]
    while len(ca.comment) < 2:
        ca.comment.append(None)
    ca.comment[1] = None
    for index, key in enumerate(keys):
        item = leading.get(key)
        if item is None:
            continue
        text, token = item
        if index == 0:
            token.value = text.lstrip()
            ca.comment[1] = [token]
        else:
            _attach_post(ca, keys[index - 1], text, token)
    if trailing is not None:
        _attach_post(ca, keys[-1], trailing[0], trailing[1])


def _attach_post(ca, key, text: str, token) -> None:
    entry = ca.items.setdefault(key, [None, None, None, None])
    while len(entry) < 4:
        entry.append(None)
    if not text.startswith("\n"):
        text = "\n" + text
    existing = entry[2].value if entry[2] is not None else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    combined = existing + (text[1:] if existing else text)
    target = entry[2] if entry[2] is not None else token
    target.value = combined
    entry[2] = target


def _merge_mapping(base: dict, incoming: dict) -> dict:
    leading, trailing = _capture_map_comments(base)
    for key in list(base.keys()):
        if key not in incoming:
            del base[key]
            ca = getattr(base, "ca", None)
            if ca is not None:
                ca.items.pop(key, None)
    for key, value in incoming.items():
        if key in base:
            merged = _merge_value(base[key], value)
            base[key] = merged
            _sync_child_comment(base, key, merged)
        else:
            base[key] = _to_rt(value)
    _restore_map_comments(base, leading, trailing)
    return base


def _sync_child_comment(mapping: dict, key, child) -> None:
    """Keep a parent's pre-value comment in sync with a nested document node."""
    ca = getattr(mapping, "ca", None)
    if ca is None or getattr(child, "ca", None) is None:
        return
    entry = ca.items.get(key)
    if not entry or len(entry) < 4:
        return
    comment = getattr(getattr(child, "ca", None), "comment", None)
    entry[3] = comment[1] if comment and len(comment) > 1 else None


def _item_name(item):
    if not isinstance(item, dict) or "name" not in item:
        return None
    name = item["name"]
    try:
        hash(name)
    except TypeError:
        return None
    return name


def _match_sequence(base: list, incoming: list) -> list:
    used: set[int] = set()
    matches: list[int | None] = [None] * len(incoming)
    by_name: dict = {}
    for index, item in enumerate(base):
        name = _item_name(item)
        if name is not None:
            by_name.setdefault(name, []).append(index)
    # Name matches win over positional matches so inserting/removing a field
    # does not shift comments onto a different node.
    for position, item in enumerate(incoming):
        name = _item_name(item)
        if name is None:
            continue
        queue = by_name.get(name) or []
        while queue and queue[0] in used:
            queue.pop(0)
        if queue:
            matched = queue.pop(0)
            matches[position] = matched
            used.add(matched)
    for position in range(len(incoming)):
        if matches[position] is None and position < len(base) and position not in used:
            matches[position] = position
            used.add(position)
    return matches


def _seq_leading_comment(ca: Any) -> dict:
    """Detach the leading comment of a sequence (keyed at index 0)."""
    leading: dict = {}
    if ca.comment and len(ca.comment) > 1 and ca.comment[1]:
        tokens = ca.comment[1]
        column = getattr(getattr(tokens[0], "start_mark", None), "column", 0) or 0
        leading[0] = (" " * column + _leading_text(tokens, True), tokens[0])
        ca.comment[1] = None
    return leading


def _detach_entry_rest(entry: Any, slot: int) -> tuple[str, object] | None:
    """Detach the following-lines comment held in ``entry[slot]``.

    Keeps only the inline part in the entry and returns ``(text, token)`` for
    the detached rest, or None when there is no rest.
    """
    token = entry[slot]
    inline, rest = _split_comment(token.value)
    entry[slot] = _token_like(token, inline) if inline else None
    if not rest:
        return None
    text = rest if rest.startswith("\n") else "\n" + rest
    return text, token


def _record_detached(detached: tuple[str, object], index: int, seq_len: int,
                     leading: dict) -> tuple[str, object] | None:
    """File a detached comment as the next item's leading comment, or return
    it as the trailing comment when it belongs past the last item."""
    if index + 1 < seq_len:
        leading[index + 1] = detached
        return None
    return detached


def _capture_dict_item_comment(item: Any, index: int, seq_len: int,
                               leading: dict) -> tuple[str, object] | None:
    keys = list(item.keys())
    item_ca = cast(Any, getattr(item, "ca", None))
    entry = item_ca.items.get(keys[-1])
    if not entry or len(entry) < 3 or entry[2] is None:
        return None
    detached = _detach_entry_rest(entry, 2)
    if detached is None:
        return None
    return _record_detached(detached, index, seq_len, leading)


def _capture_scalar_item_comment(ca: Any, index: int, seq_len: int,
                                 leading: dict) -> tuple[str, object] | None:
    entry = ca.items.get(index)
    if not entry or entry[0] is None:
        return None
    detached = _detach_entry_rest(entry, 0)
    if detached is None:
        return None
    return _record_detached(detached, index, seq_len, leading)


def _capture_seq_item_comment(ca: Any, index: int, item: Any, seq_len: int,
                              leading: dict) -> tuple[str, object] | None:
    if isinstance(item, dict) and item and getattr(item, "ca", None) is not None:
        return _capture_dict_item_comment(item, index, seq_len, leading)
    return _capture_scalar_item_comment(ca, index, seq_len, leading)


def _capture_seq_comments(seq: list) -> tuple[dict, tuple[str, object] | None, dict]:
    ca = getattr(seq, "ca", None)
    if ca is None:
        return {}, None, {}
    leading = _seq_leading_comment(ca)
    trailing = None
    for index, item in enumerate(seq):
        detached_trailing = _capture_seq_item_comment(ca, index, item, len(seq), leading)
        if detached_trailing is not None:
            trailing = detached_trailing
    entries = dict(ca.items)
    return leading, trailing, entries


def _attach_seq_post(seq: list, index: int, text: str, token) -> None:
    item = seq[index]
    if isinstance(item, dict) and item:
        _attach_post(getattr(item, "ca", None), list(item.keys())[-1], text, token)
        return
    entry = cast(Any, getattr(seq, "ca", None)).items.setdefault(index, [None, None, None, None])
    while len(entry) < 4:
        entry.append(None)
    if not text.startswith("\n"):
        text = "\n" + text
    existing = entry[0].value if entry[0] is not None else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    combined = existing + (text[1:] if existing else text)
    target = entry[0] if entry[0] is not None else token
    target.value = combined
    entry[0] = target


def _restore_seq_comments(seq: list, leading: dict,
                          trailing: tuple[str, object] | None,
                          old_to_new: dict, entries: dict) -> None:
    ca = getattr(seq, "ca", None)
    if ca is None:
        return
    new_to_old = {new: old for old, new in old_to_new.items()}
    if ca.comment is None:
        ca.comment = [None, None]
    while len(ca.comment) < 2:
        ca.comment.append(None)
    ca.comment[1] = None
    ca.items.clear()
    for old, entry in entries.items():
        new = old_to_new.get(old)
        if new is not None:
            ca.items[new] = entry
    if not seq:
        return
    for position in range(len(seq)):
        old = new_to_old.get(position)
        item = leading.get(old) if old is not None else None
        if item is None:
            continue
        text, token = item
        if position == 0:
            token.value = text.lstrip()
            ca.comment[1] = [token]
        else:
            _attach_seq_post(seq, position - 1, text, token)
    if trailing is not None:
        _attach_seq_post(seq, len(seq) - 1, trailing[0], trailing[1])


def _merge_sequence(base: list, incoming: list) -> list:
    matches = _match_sequence(base, incoming)
    old_to_new = {old: new for new, old in enumerate(matches) if old is not None}
    leading, trailing, entries = _capture_seq_comments(base)
    new_items = []
    for position, item in enumerate(incoming):
        old = matches[position]
        if old is not None:
            new_items.append(_merge_value(base[old], item))
        else:
            new_items.append(_to_rt(item))
    list.__setitem__(base, slice(None), new_items)
    _restore_seq_comments(base, leading, trailing, old_to_new, entries)
    return base


def _merge_value(base, incoming):
    """Merge ``incoming`` onto ``base`` in place, keeping round-trip metadata."""
    if isinstance(incoming, dict):
        if not isinstance(base, dict):
            return _to_rt(incoming)
        return _merge_mapping(base, incoming)
    if isinstance(incoming, list):
        if not isinstance(base, list):
            return _to_rt(incoming)
        return _merge_sequence(base, incoming)
    if base == incoming and isinstance(base, bool) == isinstance(incoming, bool):
        return base
    return _to_rt(incoming)


def _render_model(root: Path, model: dict) -> str:
    """Render a form-edited model on top of the remembered round-trip document."""
    key = _doc_key(root)
    with _RT_LOCK:
        entry = _RT_DOCS.get(key)
        if entry is None:
            entry = _document_for(root)
        source = entry["source"]
        document = entry["doc"]
        try:
            unchanged = yaml.safe_load(source) == model
        except yaml.YAMLError:
            unchanged = False
        if unchanged:
            return source
        if document is None:
            return dump_model(model)
        merged = _merge_value(document, model)
        text = _dump_rt(merged)
        _RT_DOCS[key] = {"source": text, "doc": merged}
        return text


def validate_text(text: str, base_dir: Path | None = None) -> tuple[bool, str]:
    """Parse YAML and run the real descriptor validation.

    ``base_dir`` is the directory of the descriptor being edited; relative
    references it contains (imported schema files, icons, ``ref:`` entries)
    resolve against it.
    """
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return False, f"YAML error: {e}"
    if not isinstance(data, dict):
        return False, "descriptor must be a YAML mapping"
    try:
        _load_from_text(text, base_dir)
    except Exception as e:  # noqa: BLE001 - validation boundary: descriptor load failures are returned to the UI
        return False, f"{type(e).__name__}: {e}"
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


def _preview_shared_resource_field(f: dict) -> dict:
    return {
        "name": str(f.get("name") or ""),
        "label": str(f.get("label") or f.get("name") or ""),
        "type": str(f.get("type") or "string"),
        "control": _control_for(f),
        "default": str(f.get("default") if f.get("default") is not None else ""),
        "enum": [str(v) for v in f.get("enum") or []],
        "moduleProperty": bool(f.get("moduleProperty", True)),
        "optional": bool(f.get("optional")),
        "visibleWhen": alias_value(
            f, "visibleWhen", "visible_when", "showWhen", "show_when", "shownWhen"),
        "enabledWhen": f.get("enabledWhen"),
        "requiredWhen": f.get("requiredWhen"),
        "readOnly": bool(f.get("readOnly")),
        "placeholder": f.get("placeholder"),
        "group": f.get("group"),
    }


def _preview_shared_resource_sections(fields: Any) -> list[dict]:
    sections: list[dict] = []
    by_name: dict[str, dict] = {}
    for f in fields or []:
        if not isinstance(f, dict) or f.get("hidden"):
            continue
        sec = str(f.get("section") or "General")
        if sec not in by_name:
            by_name[sec] = {"name": sec, "fields": []}
            sections.append(by_name[sec])
        by_name[sec]["fields"].append(_preview_shared_resource_field(f))
    return sections


def _add_inheritance_preview(preview: dict, entry: dict) -> dict:
    if entry.get("abstract"):
        preview["abstract"] = True
    if entry.get("extends"):
        preview["extends"] = entry.get("extends")
    return preview


def _preview_shared_resource(sr: dict) -> dict:
    return _add_inheritance_preview({
        "name": sr.get("name"),
        "displayName": alias_value(sr, "displayName", "display_name") or sr.get("name"),
        "sections": _preview_shared_resource_sections(sr.get("fields")),
    }, sr)


def _preview_activity_fields(act: dict, key: str) -> list[dict]:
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


def _preview_activity_property(x: dict) -> dict:
    control = str(x.get("control") or "")
    # Controls bound manually (datetime, table, activityReference, radio)
    # default to no module property in the descriptor; mirror that here.
    # A button has no model value at all, so it is never a module property.
    module_property = x.get("moduleProperty")
    if module_property is None:
        module_property = control.lower() not in (
            "datetime", "table", "activityreference", "radio", "button")
    return {
        "name": str(x.get("name") or ""),
        "label": str(x.get("label") or x.get("name") or ""),
        "type": str(x.get("type") or "string"),
        "tab": str(x.get("tab") or "general"),
        "control": control,
        "enum": [str(v) for v in x.get("enum") or []],
        "valuesFrom": x.get("valuesFrom"),
        "validation": x.get("validation"),
        "moduleProperty": bool(module_property),
        "columns": x.get("columns"),
        "activityFilter": x.get("activityFilter"),
    }


def _preview_activity_properties(act: dict) -> list[dict]:
    properties = []
    for x in act.get("properties") or []:
        if isinstance(x, dict):
            properties.append(_preview_activity_property(x))
    return properties


def _preview_schema_ref(act: dict, sub: str) -> dict | None:
    """The imported-schema reference of one section, for display only.

    The YAML model keeps the ``*Schema`` key untouched (the designer never
    inlines the imported fields), so the preview carries the reference
    alongside the (then empty) inline field list.
    """
    ref = act.get(f"{sub}Schema")
    if not isinstance(ref, dict):
        return None
    out = {key: str(ref[key]) for key in ("file", "element", "message")
           if ref.get(key) is not None}
    return out or None


def _add_schema_refs(preview: dict, act: dict) -> None:
    for sub in ("input", "output", "fault"):
        ref = _preview_schema_ref(act, sub)
        if ref is not None:
            preview[f"{sub}Schema"] = ref


def _preview_activity(act: dict) -> dict:
    preview = {
        "name": act.get("name"),
        "kind": act.get("kind") or "sync",
        "input": _preview_activity_fields(act, "input"),
        "output": _preview_activity_fields(act, "output"),
        "fault": _preview_activity_fields(act, "fault"),
        "properties": _preview_activity_properties(act),
    }
    _add_schema_refs(preview, act)
    custom_tabs = [
        {"name": str(t.get("name") or ""), "label": str(t.get("label") or t.get("name") or "")}
        for t in act.get("customTabs") or [] if isinstance(t, dict)
    ]
    if custom_tabs:
        preview["customTabs"] = custom_tabs
    return _add_inheritance_preview(preview, act)


def preview_structure(model: dict) -> dict:
    """Approximate the Studio UI the descriptor would generate."""
    raw_palette = model.get("palette")
    palette = raw_palette if isinstance(raw_palette, dict) else {}
    preview: dict = {
        "palette": alias_value(palette, "displayName", "display_name")
        or palette.get("name") or "Palette",
        "sharedResources": [],
        "activities": [],
    }
    for sr in model.get("sharedResources") or []:
        if isinstance(sr, dict):
            preview["sharedResources"].append(_preview_shared_resource(sr))
    for act in model.get("activities") or []:
        if isinstance(act, dict):
            preview["activities"].append(_preview_activity(act))
    return preview


def descriptor_state(root: Path, remember: bool = True) -> dict:
    """Read, remember and validate one descriptor.

    Public shared API used by both the designer UI and the MCP server: returns
    the raw YAML, the parsed model and the real-parser validation outcome.
    ``remember`` keeps the text in the designer's round-trip cache (used to
    preserve comments on form edits); the MCP server passes ``False``.
    """
    if root.exists():
        try:
            text = read_descriptor_text(root)
        except ValueError as e:
            return {"path": str(root), "yaml": "", "model": {}, "ok": False,
                    "error": str(e)}
        try:
            model = yaml.safe_load(text) or {}
        except yaml.YAMLError as e:
            return {"path": str(root), "yaml": text, "model": {}, "ok": False, "error": f"YAML error: {e}"}
        if remember:
            _remember_document(root, text)
    else:
        model = json.loads(json.dumps(STARTER))
        text = dump_model(model)
        if remember:
            _remember_document(root, text)
    ok, error = validate_text(text, root.parent)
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
    root = Path(descriptor).expanduser().resolve()
    httpd = ThreadingHTTPServer((host, port), make_handler(root))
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
