"""Shared helpers: escaping, descriptor access, page names and notes."""

from __future__ import annotations

import html
import re
from typing import Any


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


def activity_page_name(activity: Any) -> str:
    return f"activity-{_slug(_attr(activity, 'name', 'activity'))}.html"


def resource_page_name(resource: Any) -> str:
    return f"resource-{_slug(_attr(resource, 'name', 'resource'))}.html"


def _palette(descriptor: Any) -> Any:
    return _attr(descriptor, "palette")


def _activities(descriptor: Any) -> list:
    return list(_attr(descriptor, "activities", []) or [])


def _resources(descriptor: Any) -> list:
    return list(_attr(descriptor, "shared_resources", []) or [])


def _display_name(descriptor: Any) -> str:
    palette = _palette(descriptor)
    return str(_attr(palette, "display_name", "") or _attr(palette, "name", "Palette"))


def _documentation(descriptor: Any) -> tuple[str, list[tuple[str, str]]]:
    palette = _palette(descriptor)
    doc = _attr(palette, "documentation", None)
    if doc is None:
        doc = _attr(descriptor, "documentation", None)
    if doc is None:
        return "", []
    overview = str(_attr(doc, "overview", "") or "")
    links = []
    for link in _attr(doc, "links", []) or []:
        label = str(_attr(link, "label", "") or "")
        url = str(_attr(link, "url", "") or "")
        links.append((label, url))
    return overview, links


def _resource_pages(descriptor: Any) -> dict[str, str]:
    return {str(_attr(r, "name", "")): resource_page_name(r) for r in _resources(descriptor)}


def _extends_note(entry: Any, noun: str) -> str:
    parent = str(_attr(entry, "extends", "") or "")
    if not parent:
        return ""
    return (f"<p>Inheritance: this {noun} extends <code>{_esc(parent)}</code>; "
            "properties and fields inherited from it are shown below as its own.</p>")
