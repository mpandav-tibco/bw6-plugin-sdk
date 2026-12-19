"""Orchestration of the generated user guide pages."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .metadata import (
    _activities,
    _attr,
    _display_name,
    _resource_pages,
    _resources,
    activity_page_name,
    resource_page_name,
)
from .page import _page
from .pages_activity import _activity_body
from .pages_guide import (
    _error_codes_body,
    _getting_started_body,
    _installation_body,
    _log_levels_body,
    _troubleshooting_body,
)
from .pages_index import _index_body
from .pages_resource import _resource_body
from .primitives import STYLE_CSS


def render_docs(descriptor: Any) -> dict[str, str]:
    """Return ``{file name: content}`` for the whole guide (LF, deterministic)."""
    resource_pages = _resource_pages(descriptor)
    pages: dict[str, str] = {"style.css": STYLE_CSS}
    pages["index.html"] = _page(descriptor, f"{_display_name(descriptor)} user guide",
                                _index_body(descriptor))
    pages["installation.html"] = _page(descriptor, "Installation",
                                       _installation_body(descriptor))
    pages["getting-started.html"] = _page(descriptor, "Getting started",
                                          _getting_started_body(descriptor))
    for activity in _activities(descriptor):
        name = str(_attr(activity, "name", "Activity"))
        pages[activity_page_name(activity)] = _page(
            descriptor, name, _activity_body(descriptor, activity, resource_pages))
    for resource in _resources(descriptor):
        name = str(_attr(resource, "display_name", "") or _attr(resource, "name", "Resource"))
        pages[resource_page_name(resource)] = _page(
            descriptor, name, _resource_body(descriptor, resource))
    pages["error-codes.html"] = _page(descriptor, "Error codes",
                                      _error_codes_body(descriptor))
    pages["log-levels.html"] = _page(descriptor, "Log levels",
                                     _log_levels_body(descriptor))
    pages["troubleshooting.html"] = _page(descriptor, "Troubleshooting",
                                          _troubleshooting_body(descriptor))
    return pages


def generate_docs(descriptor: Any, out_dir: str | Path) -> list[Path]:
    """Write the guide to ``out_dir`` and return the written paths (sorted)."""
    pages = render_docs(descriptor)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name in sorted(pages):
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pages[name].encode("utf-8"))
        written.append(path)
    return written
