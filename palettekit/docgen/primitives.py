"""HTML rendering primitives for the generated user guide."""
from __future__ import annotations

import html
import re
from typing import Any

STYLE_CSS = """\
:root { color-scheme: light dark; }
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; line-height: 1.5;
  margin: 0 auto; max-width: 62rem; padding: 1rem 1.25rem 3rem;
  background: #ffffff; color: #1a1a1a; }
a { color: #0645ad; }
a:focus-visible, a:hover { outline: 2px solid #0645ad; outline-offset: 2px; }
nav ul { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; list-style: none; padding: 0; }
nav a { text-decoration: none; }
table { border-collapse: collapse; margin: 1rem 0; width: 100%; }
caption { text-align: left; font-weight: 600; padding-bottom: 0.25rem; }
th, td { border: 1px solid #8a8a8a; padding: 0.35rem 0.5rem; text-align: left;
  vertical-align: top; }
thead th { background: #eeeeee; }
code, pre { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; }
pre { border: 1px solid #8a8a8a; padding: 0.75rem; overflow-x: auto; }
h1 { border-bottom: 2px solid #8a8a8a; padding-bottom: 0.25rem; }
footer { border-top: 1px solid #8a8a8a; margin-top: 3rem; font-size: 0.9em; }
@media (prefers-color-scheme: dark) {
  body { background: #161616; color: #e8e8e8; }
  a { color: #8ab4f8; }
  a:focus-visible, a:hover { outline-color: #8ab4f8; }
  thead th { background: #2a2a2a; }
  th, td, pre { border-color: #6a6a6a; }
  h1, footer { border-color: #6a6a6a; }
}
"""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _text(value: Any) -> str:
    value = "" if value is None else str(value)
    return _esc(value) if value.strip() else "—"


def _slug(name: Any) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", str(name)).strip("-").lower()
    return slug or "unnamed"


def _paragraphs(text: str) -> str:
    parts = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    if not parts:
        return ""
    return "\n".join(f"<p>{_esc(p)}</p>" for p in parts)


def _table(headers: list[str], rows_html: list[str], caption: str = "") -> str:
    head = "".join(f'<th scope="col">{_esc(h)}</th>' for h in headers)
    caption_html = f"<caption>{_esc(caption)}</caption>" if caption else ""
    return (f"<table>{caption_html}<thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(rows_html)}</tbody></table>")


def _row(cells: list[str]) -> str:
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def _link(filename: str, label: str) -> str:
    return f'<a href="{_esc(filename)}">{_esc(label)}</a>'
