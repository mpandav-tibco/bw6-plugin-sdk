"""Descriptor document state, validation and round-trip rendering."""
from __future__ import annotations

import contextlib
import json
import os
import threading
from pathlib import Path

import yaml

from .. import output
from ..descriptor import load
from .files import read_descriptor_text
from .roundtrip import _merge_value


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
