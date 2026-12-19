"""Shared-resource page builder."""

from __future__ import annotations

from typing import Any

from ._common import _activities, _attr, _esc, _extends_note, _text, activity_page_name
from ._fields import (
    _field_control,
    _field_notes,
    _field_required_html,
    _flatten_fields,
)
from ._markdown import _link, _row, _table
from ._rules import _rules_text, _validation_text


def _resource_field_rows(fields: list, labels: dict[str, str]) -> list[str]:
    rows = []
    for path, fld in _flatten_fields(fields):
        enum = _attr(fld, "enum", None) or []
        allowed = _esc(", ".join(str(v) for v in enum)) if enum else "—"
        validation = _validation_text(_attr(fld, "validation", None))
        if validation:
            allowed = f"{allowed}; Validation: {validation}" if enum else f"Validation: {validation}"
        rules = _rules_text(fld, labels)
        rows.append(_row([
            _text(_attr(fld, "label", "") or _attr(fld, "name", "")),
            f"<code>{_esc(path)}</code>",
            _text(_attr(fld, "type", "string")),
            _text(_field_control(fld)),
            _text(_attr(fld, "default", "")),
            _field_required_html(fld, labels),
            _text(_attr(fld, "tooltip", "")),
            allowed,
            _text("; ".join(rules)),
            _esc(_field_notes(fld)) if _field_notes(fld) else "—",
        ]))
    return rows


def _sections_in_order(fields: list) -> list[str]:
    sections = []
    for fld in fields or []:
        section = str(_attr(fld, "section", "General") or "General")
        if section not in sections:
            sections.append(section)
    return sections


def _sorted_section_fields(fields: list, section: str) -> list:
    indexed = [(i, f) for i, f in enumerate(fields or [])
               if str(_attr(f, "section", "General") or "General") == section]
    indexed.sort(key=lambda pair: (-int(_attr(pair[1], "priority", 0) or 0), pair[0]))
    return [f for _i, f in indexed]


def _native_ref_rows(resource: Any) -> list[str]:
    rows = []
    for path, fld in _flatten_fields(list(_attr(resource, "fields", []) or [])):
        resource_type = _attr(fld, "resource_type", None)
        if not resource_type:
            continue
        dependency = "Optional" if bool(_attr(fld, "optional", False)) else "Mandatory"
        rows.append(_row([
            f"<code>{_esc(path)}</code>",
            f"<code>{_esc(resource_type)}</code>",
            _text(_attr(fld, "resource_file_extension", "")),
            _text(_attr(fld, "resource_viewer", "resource")),
            dependency,
        ]))
    return rows


def _native_refs_section(resource: Any) -> str:
    native = _native_ref_rows(resource)
    if not native:
        return ""
    return "\n".join([
        "<h2>Native BW resources referenced</h2>",
        "<p>Fields that pick a native BW shared resource. The picked "
        "resource is handed to the runtime; a mandatory reference "
        "keeps the resource unresolved until one is picked.</p>",
        _table(["Field", "Resource type (QName)", "File extension",
                "Viewer", "Dependency"], native,
               caption="Native BW resource references"),
    ])


def _used_by_html(descriptor: Any, resource_name: str) -> str:
    def uses(activity: Any) -> bool:
        if str(_attr(activity, "resource", "") or "") == resource_name:
            return True
        return any(str(_attr(p, "resource", "") or "") == resource_name
                   for p in (_attr(activity, "properties", []) or []))

    used_by = [a for a in _activities(descriptor) if uses(a)]
    if not used_by:
        return ""
    links = ", ".join(_link(activity_page_name(a), str(_attr(a, "name", "")))
                      for a in used_by)
    return f"<p>Used by: {links}.</p>"


def _resource_body(descriptor: Any, resource: Any) -> str:
    name = str(_attr(resource, "name", "Resource"))
    display = str(_attr(resource, "display_name", "") or name)
    fields = list(_attr(resource, "fields", []) or [])
    labels = {str(_attr(f, "name", "")): str(_attr(f, "label", "") or _attr(f, "name", ""))
              for f in fields}
    parts = [
        f"<h1>{_esc(display)}</h1>",
        f"<p>Shared resource <code>{_esc(name)}</code>. Create this resource in "
        "the BW application, set its fields, then bind it from an activity "
        "(see the activity pages).</p>",
    ]
    extends_note = _extends_note(resource, "shared resource")
    if extends_note:
        parts.append(extends_note)
    if not fields:
        parts.append("<p>No fields are declared for this shared resource.</p>")
    for section in _sections_in_order(fields):
        section_fields = _sorted_section_fields(fields, section)
        parts.append(f"<h2>{_esc(section)}</h2>")
        parts.append(_table(
            ["Label", "Name", "Type", "Control", "Default", "Required", "Tooltip",
             "Allowed values", "Rules", "Notes"],
            _resource_field_rows(section_fields, labels), caption=f"{section} fields"))
    parts += [p for p in (_native_refs_section(resource), _used_by_html(descriptor, name)) if p]
    return "\n".join(parts)
