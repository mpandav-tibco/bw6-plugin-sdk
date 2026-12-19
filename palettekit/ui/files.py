"""Project file-tree and file read/write helpers for the designer UI."""
from __future__ import annotations

from pathlib import Path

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
