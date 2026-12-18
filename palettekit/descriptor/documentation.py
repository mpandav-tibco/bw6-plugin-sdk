"""Parse and merge palette/descriptor documentation."""

from __future__ import annotations

from urllib.parse import urlparse

from .model import DocumentationLink, PaletteDocumentation


def _parse_documentation_link(item: object, owner: str) -> DocumentationLink:
    if not isinstance(item, dict):
        raise ValueError(f"{owner}: each link must be a mapping with 'label' and 'url'")
    unknown = sorted(set(item) - {"label", "url"})
    if unknown:
        raise ValueError(f"{owner}: unknown link key(s) {unknown}; allowed keys are 'label' and 'url'")
    label = item.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{owner}: link label must be a non-empty string")
    url = item.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValueError(f"{owner}: link url must be a non-empty string")
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(
            f"{owner}: link url must be an http or https URL with a host: {url!r}")
    return DocumentationLink(label=label, url=url.strip())


def _parse_documentation(raw: object, owner: str) -> PaletteDocumentation:
    if raw is None:
        return PaletteDocumentation()
    if not isinstance(raw, dict):
        raise ValueError(f"{owner} must be a mapping with 'overview' and 'links'")
    unknown = sorted(set(raw) - {"overview", "links"})
    if unknown:
        raise ValueError(f"{owner}: unknown key(s) {unknown}; allowed keys are 'overview' and 'links'")
    overview = raw.get("overview", "")
    if overview is None:
        overview = ""
    if not isinstance(overview, str):
        raise ValueError(f"{owner}.overview must be a string")
    links_raw = raw.get("links", [])
    if links_raw is None:
        links_raw = []
    if not isinstance(links_raw, list):
        raise ValueError(f"{owner}.links must be a list of links")
    return PaletteDocumentation(
        overview=overview,
        links=[_parse_documentation_link(item, f"{owner}.links") for item in links_raw],
    )


def _merge_documentation(top: PaletteDocumentation, nested: PaletteDocumentation) -> PaletteDocumentation:
    links = list(top.links)
    seen = {(link.label, link.url) for link in links}
    for link in nested.links:
        if (link.label, link.url) not in seen:
            links.append(link)
            seen.add((link.label, link.url))
    return PaletteDocumentation(overview=nested.overview or top.overview, links=links)
