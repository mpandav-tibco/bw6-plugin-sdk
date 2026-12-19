"""Index and guide pages for the generated user guide."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .metadata import (
    _activities,
    _attr,
    _display_name,
    _documentation,
    _palette,
    _resources,
    activity_page_name,
    resource_page_name,
)
from .primitives import _esc, _link, _paragraphs, _row, _table, _text

_GUIDE_PAGES = (
    ("installation.html", "Installation", "Install, verify and uninstall the palette."),
    ("getting-started.html", "Getting started", "Create a BW application and use an activity."),
    ("error-codes.html", "Error codes", "Message codes the generated palette can raise."),
    ("log-levels.html", "Log levels", "How the palette logs and how to raise the level."),
    ("troubleshooting.html", "Troubleshooting", "Fix common installation and setup problems."),
)


def _overview_section(descriptor: Any, overview: str) -> str:
    if overview.strip():
        return "\n".join(["<h2>Overview</h2>", _paragraphs(overview)])
    display = _display_name(descriptor)
    version = str(_attr(_palette(descriptor), "version", "") or "")
    return (f"<p>This guide describes the <strong>{_esc(display)}</strong> palette"
            f" (version {_esc(version)}), generated with PaletteKit from its "
            "descriptor. It covers installation, getting started, every "
            "activity and shared resource, error codes and log levels.</p>")


def _facts_table(descriptor: Any) -> str:
    palette = _palette(descriptor)
    fact_rows = [
        _row(["Name", f"<code>{_esc(_attr(palette, 'name', ''))}</code>"]),
        _row(["Display name", _text(_display_name(descriptor))]),
        _row(["Package", f"<code>{_esc(_attr(palette, 'package', ''))}</code>"]),
        _row(["Version", _text(_attr(palette, "version", ""))]),
        _row(["Provider", _text(_attr(palette, "provider", ""))]),
        _row(["Namespace", f"<code>{_esc(_attr(palette, 'namespace', ''))}</code>"]),
    ]
    return "\n".join(["<h2>Palette</h2>",
                      _table(["Item", "Value"], fact_rows, caption="Palette facts")])


def _activities_table(descriptor: Any) -> str:
    rows = [_row([
        f"<code>{_esc(_attr(a, 'name', ''))}</code>",
        _text(_attr(a, "kind", "sync")),
        _text(_attr(a, "description", "")),
        _link(activity_page_name(a), "Open guide"),
    ]) for a in _activities(descriptor)]
    return "\n".join(["<h2>Activities</h2>",
                      _table(["Activity", "Kind", "Description", "Guide"], rows,
                             caption="Activities in this palette")])


def _resources_section(descriptor: Any) -> str:
    resources = _resources(descriptor)
    if not resources:
        return "<h2>Shared resources</h2><p>This palette declares no shared resources.</p>"
    rows = [_row([
        f"<code>{_esc(_attr(r, 'name', ''))}</code>",
        _text(_attr(r, "display_name", "") or _attr(r, "name", "")),
        str(len(list(_attr(r, "fields", []) or []))),
        _link(resource_page_name(r), "Open guide"),
    ]) for r in resources]
    return "\n".join(["<h2>Shared resources</h2>",
                      _table(["Resource", "Display name", "Fields", "Guide"], rows,
                             caption="Shared resources in this palette")])


def _guide_pages_table() -> str:
    rows = [_row([_link(fname, label), _text(desc)]) for fname, label, desc in _GUIDE_PAGES]
    return "\n".join(["<h2>Guide pages</h2>",
                      _table(["Page", "What it covers"], rows, caption="Guide pages")])


def _links_section(links: list[tuple[str, str]]) -> str:
    valid = [(label, url) for label, url in links if _is_http_url(url)]
    if not valid:
        return ""
    items = "".join(
        f'<li><a href="{_esc(url)}" rel="noopener noreferrer">{_esc(label)}</a></li>'
        for label, url in valid)
    return f"<h2>Links</h2><ul>{items}</ul>"


def _is_http_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _index_body(descriptor: Any) -> str:
    overview, links = _documentation(descriptor)
    parts = [
        f"<h1>{_esc(_display_name(descriptor))} user guide</h1>",
        _overview_section(descriptor, overview),
        _facts_table(descriptor),
        _activities_table(descriptor),
        _resources_section(descriptor),
        _guide_pages_table(),
        _links_section(links),
        "<p>Content is generated from the palette descriptor only; "
        "there are no screenshots.</p>",
    ]
    return "\n".join(p for p in parts if p)
