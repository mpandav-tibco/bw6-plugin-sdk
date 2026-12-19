"""Small HTML rendering primitives: paragraphs, tables, rows and links."""

from __future__ import annotations

import re

from ._common import _esc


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
