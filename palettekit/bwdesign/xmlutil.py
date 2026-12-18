"""XML escaping helpers for generated BW resource and process files."""

from __future__ import annotations


def _escape_xml_attr(value: str) -> str:
    """Escape *value* for a double-quoted XML attribute."""
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _xml_text(value: object) -> str:
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))
