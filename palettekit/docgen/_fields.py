"""Field and schema helpers: flattening, controls, notes and schema tables."""

from __future__ import annotations

from typing import Any

from ._common import _attr, _esc, _text
from ._markdown import _row, _table
from ._rules import _rule_words


def _flatten_fields(fields: list, prefix: str = ""):
    for fld in fields or []:
        name = str(_attr(fld, "name", ""))
        path = f"{prefix}.{name}" if prefix else name
        yield path, fld
        yield from _flatten_fields(list(_attr(fld, "fields", []) or []), path)


def _array_detail(fld: Any) -> str:
    item_name = _attr(fld, "item_name", None)
    if item_name:
        return f"items named {item_name}"
    return f"of {_attr(fld, 'item_type', None) or 'string'}"


def _schema_notes(fld: Any, ftype: str) -> list[str]:
    notes = []
    enum = _attr(fld, "enum", None) or []
    if enum:
        notes.append(", ".join(str(v) for v in enum))
    if ftype == "array":
        notes.append(_array_detail(fld))
    return notes


def _schema_field_rows(fields: list) -> list[str]:
    rows = []
    for path, fld in _flatten_fields(fields):
        ftype = str(_attr(fld, "type", "string") or "string")
        notes = _schema_notes(fld, ftype)
        optional = bool(_attr(fld, "optional", False))
        rows.append(_row([
            f"<code>{_esc(path)}</code>",
            _text(ftype),
            "Optional" if optional else "Required",
            _esc("; ".join(notes)) if notes else "—",
        ]))
    return rows


def _schema_section(heading: str, fields: list, empty_text: str) -> str:
    parts = [f"<h2>{_esc(heading)}</h2>"]
    if not fields:
        parts.append(f"<p>{_esc(empty_text)}</p>")
        return "\n".join(parts)
    parts.append(_table(["Field", "Type", "Required", "Allowed values / items"],
                        _schema_field_rows(fields), caption=f"{heading} fields"))
    return "\n".join(parts)


def _field_control_by_type(fld: Any, ftype: str) -> str:
    if ftype in ("int", "integer", "short", "long"):
        return "spinner"
    if (_attr(fld, "enum", None) or []) and ftype == "string":
        return "combo"
    if ftype == "file":
        return "file picker"
    if ftype == "password":
        return "password"
    return "text"


def _field_control(fld: Any) -> str:
    ftype = str(_attr(fld, "type", "string") or "string").lower()
    control = str(_attr(fld, "control", "") or "").lower().strip()
    if ftype in ("boolean", "bool"):
        return "checkbox"
    if _attr(fld, "resource_type", None):
        return "BW resource picker"
    if control == "keyvalue":
        return "key/value table"
    if control == "table":
        return "table"
    if control.lower() == "activityreference":
        return "activity reference"
    if control:
        return control
    return _field_control_by_type(fld, ftype)


def _group_text(fld: Any) -> str:
    group = _attr(fld, "group", None)
    if not group:
        return ""
    if isinstance(group, dict):
        label = str(group.get("label") or group.get("name") or "")
        collapsed = " (collapsed)" if group.get("collapsed") else ""
    else:
        label, collapsed = str(group), ""
    return f"Group: {label}{collapsed}" if label else ""


def _columns_note(fld: Any) -> str:
    columns = _attr(fld, "columns", None) or []
    if not columns:
        return ""
    labels = [str(_attr(c, "label", "") or _attr(c, "name", "")) for c in columns]
    return "Table columns: " + ", ".join(labels)


def _activity_filter_note(fld: Any) -> str:
    allowed = _attr(fld, "activity_filter", None) or _attr(fld, "activityFilter", None) or []
    if not allowed:
        return ""
    return "Activities: " + ", ".join(str(a) for a in allowed)


def _bw_resource_note(fld: Any) -> str:
    resource_type = _attr(fld, "resource_type", None)
    if not resource_type:
        return ""
    ext = _attr(fld, "resource_file_extension", "") or "?"
    viewer = _attr(fld, "resource_viewer", "resource") or "resource"
    return f"BW resource {resource_type} (file extension {ext}, {viewer} viewer)"


def _value_map_note(fld: Any) -> str:
    value_map = _attr(fld, "value_map", None)
    if isinstance(value_map, dict) and value_map.get("field"):
        return f"Value mapped from {value_map['field']}"
    return ""


def _field_notes_list(fld: Any) -> list[str]:
    notes = []
    if bool(_attr(fld, "hidden", False)):
        notes.append("Hidden in the editor (saved, not shown)")
    if bool(_attr(fld, "read_only", False)):
        notes.append("Read-only")
    placeholder = _attr(fld, "placeholder", "")
    if placeholder:
        notes.append(f"Placeholder: {placeholder}")
    notes += [n for n in (_group_text(fld), _columns_note(fld), _value_map_note(fld),
                          _bw_resource_note(fld), _activity_filter_note(fld)) if n]
    return notes


def _field_notes(fld: Any) -> str:
    return "; ".join(str(n) for n in _field_notes_list(fld))


def _field_required_html(fld: Any, labels: dict[str, str]) -> str:
    rule = _attr(fld, "required_when", None)
    if rule is not None:
        return _esc(_rule_words(rule, labels, "Required"))
    return "Optional" if bool(_attr(fld, "optional", False)) else "Required"
