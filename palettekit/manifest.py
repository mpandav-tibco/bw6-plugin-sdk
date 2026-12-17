"""Small helpers for OSGi bundle manifests."""

from __future__ import annotations

import zipfile
import zlib
from pathlib import Path


def unfold(text: str) -> str:
    """Join manifest continuation lines (a leading single space)."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for line in text.split("\n"):
        if line.startswith(" ") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return "\n".join(lines)


def read_text(path: Path) -> str:
    if path.is_dir():
        manifest = path / "META-INF" / "MANIFEST.MF"
        return manifest.read_text(errors="ignore") if manifest.is_file() else ""
    if path.suffix == ".jar" and zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path) as z:
                return z.read("META-INF/MANIFEST.MF").decode("utf-8", "ignore")
        except (OSError, KeyError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error):
            # Unreadable/corrupt jar, unsupported compression, or no such entry.
            return ""
    return path.read_text(errors="ignore") if path.is_file() else ""


def headers(path: Path) -> list[list[str]]:
    out: list[list[str]] = []
    for line in unfold(read_text(path)).split("\n"):
        if ":" in line:
            name, value = line.split(":", 1)
            out.append([name.strip(), value.strip()])
    return out


def get(headers_list: list[list[str]], name: str) -> str | None:
    for header, value in headers_list:
        if header.lower() == name.lower():
            return value
    return None


def entries(value: str | None) -> list[str]:
    """Split a manifest header value on commas outside quotes."""
    if not value:
        return []
    out, current, quoted = [], "", False
    for ch in value:
        if ch == '"':
            quoted = not quoted
        if ch == "," and not quoted:
            out.append(current.strip())
            current = ""
        else:
            current += ch
    if current.strip():
        out.append(current.strip())
    return [e for e in out if e]


def symbolic_name(path: Path) -> str | None:
    value = get(headers(path), "Bundle-SymbolicName")
    return value.split(";")[0].strip() if value else None


def version(path: Path) -> str | None:
    return get(headers(path), "Bundle-Version")


def merge(headers_list: list[list[str]], name: str, entry: str) -> None:
    for header in headers_list:
        if header[0].lower() == name.lower():
            parts = entries(header[1])
            if entry not in parts:
                parts.append(entry)
            header[1] = ",".join(parts)
            return
    headers_list.append([name, entry])


def fold(name: str, value: str) -> str:
    """Fold a header to the 72-byte manifest limit."""
    lines = []
    current = f"{name}: {value}"
    first = True
    while len(current.encode("utf-8")) > 72:
        raw = current.encode("utf-8")
        cut = 72
        # Never break right after "name: " (that would leave the value on a
        # continuation line with an empty first line). Continuation lines
        # start with the mandatory space, so a break at 1 makes no progress.
        floor = len(name) + 2 if first else 1
        while cut > floor and raw[cut - 1:cut] not in (b",", b" "):
            cut -= 1
        if cut <= floor:
            cut = 72
        lines.append(raw[:cut].decode("utf-8", "ignore"))
        current = " " + raw[cut:].decode("utf-8", "ignore")
        first = False
    lines.append(current)
    return "\n".join(lines)


def write(path: Path, headers_list: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(fold(n, v) for n, v in headers_list) + "\n")
