"""Descriptor metadata helpers for the generated user guide."""
from __future__ import annotations

from typing import Any

from .primitives import _attr, _esc, _link, _slug

KIND_TEXT = {
    "sync": (
        "Synchronous: the activity runs in the process flow and the process "
        "waits for it to finish. It receives the mapped input, produces the "
        "output (or a fault) and then the flow continues."
    ),
    "async": (
        "Asynchronous: the activity submits its work as a separate job and "
        "signals completion when the work is done, so long-running work does "
        "not block the thread that started it. The process continues with "
        "the output (or a fault) once the job signals done."
    ),
    "starter": (
        "Starter: this is an event source. It starts a new process instance "
        "for each event it emits, so it has no input from a preceding "
        "activity; its output is the event payload that starts the process."
    ),
    "signalin": (
        "Signal-in: the activity runs inside a process instance and waits "
        "for a signal to arrive before the flow continues past it."
    ),
}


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


def _comparison_conditions(rule: Any, label: str) -> list[str]:
    conditions = []
    equals = _attr(rule, "equals", None)
    if equals is not None and str(equals) != "":
        conditions.append(f"{label} equals {equals}")
    not_equals = _attr(rule, "not_equals", None)
    if not_equals is None:
        not_equals = _attr(rule, "notEquals", None)
    if not_equals is not None and str(not_equals) != "":
        conditions.append(f"{label} does not equal {not_equals}")
    return conditions


def _in_values(rule: Any) -> list:
    for attr in ("in_values", "inValues", "values", "in"):
        values = _attr(rule, attr, None)
        if values:
            return list(values)
    return []


def _rule_words(rule: Any, labels: dict[str, str], verb: str) -> str:
    field = str(_attr(rule, "field", "") or "")
    label = labels.get(field, field or "another field")
    conditions = _comparison_conditions(rule, label)
    in_values = _in_values(rule)
    if in_values:
        conditions.append(f"{label} is one of: {', '.join(str(v) for v in in_values)}")
    condition = " and ".join(conditions) if conditions else f"{label} changes"
    return f"{verb} when {condition}"


def _rules_text(item: Any, labels: dict[str, str]) -> list[str]:
    texts = []
    for attr, verb in (("visible_when", "Visible"), ("enabled_when", "Enabled"),
                       ("required_when", "Required")):
        rule = _attr(item, attr, None)
        if rule is not None:
            texts.append(_rule_words(rule, labels, verb))
    return texts


def _validation_text(validation: Any) -> str:
    if not isinstance(validation, dict) or not validation:
        return ""
    parts = []
    if validation.get("min") is not None:
        parts.append(f"minimum {validation['min']}")
    if validation.get("max") is not None:
        parts.append(f"maximum {validation['max']}")
    if validation.get("regex"):
        parts.append(f"must match {_esc(validation['regex'])}")
    return "; ".join(parts)


def _values_from_text(source: Any) -> str:
    if source is None:
        return ""
    if isinstance(source, str):
        return f"Values from property {_esc(source)}"
    prop = _attr(source, "property", None)
    if prop:
        return f"Values from property {_esc(prop)}"
    resource = _attr(source, "resource", None)
    field = _attr(source, "field", None)
    if resource:
        return f"Values from {_esc(resource)} field {_esc(field or '')}"
    return ""


def _tab_of(prop: Any) -> str:
    return str(_attr(prop, "tab", "general") or "general")


def _is_first_general(activity: Any, prop: Any) -> bool:
    props = list(_attr(activity, "properties", []) or [])
    general = [p for p in props if _tab_of(p) == "general"]
    first = general[0] if general else (props[0] if props else None)
    if first is prop:
        return True
    if first is None:
        return False
    first_name = _attr(first, "name", None)
    return bool(first_name) and first_name == _attr(prop, "name", None)


def _looks_plain(prop: Any) -> bool:
    return bool(_attr(prop, "control", None) or _attr(prop, "enum", None)
                or _attr(prop, "values_from", None))


def _custom_tabs(activity: Any) -> list:
    return list(_attr(activity, "custom_tabs", None) or _attr(activity, "customTabs", None) or [])


def _property_control(activity: Any, prop: Any) -> str:
    if _tab_of(prop) not in ("general", "advanced"):
        return "custom (hand-written section)"
    if _attr(prop, "resource_type", None):
        return "BW resource reference"
    if _attr(prop, "resource", None):
        return "shared resource reference"
    if _attr(activity, "resource", None) and _is_first_general(activity, prop) \
            and not _looks_plain(prop):
        return "shared resource reference"
    return _inferred_control(prop)


def _declared_control(prop: Any, control: str) -> str:
    if control == "radio" and bool(_attr(prop, "module_property", True)):
        return "combo"
    if control == "activityreference":
        return "activity reference"
    return control


def _inferred_control(prop: Any) -> str:
    ptype = str(_attr(prop, "type", "string") or "string").lower()
    control = str(_attr(prop, "control", "") or "").lower().strip()
    if ptype in ("boolean", "bool"):
        return "checkbox"
    if control:
        return _declared_control(prop, control)
    if ptype in ("int", "integer", "short"):
        return "spinner"
    if _attr(prop, "enum", None) or _attr(prop, "values_from", None):
        return "combo"
    if ptype == "password":
        return "password"
    return "text"


def _resource_target_html(name: Any, resource_pages: dict[str, str]) -> str:
    page = resource_pages.get(str(name))
    if page:
        return _link(page, str(name))
    return f"<code>{_esc(name)}</code>"


def _property_ref_parts(prop: Any, resource_pages: dict[str, str]) -> list[str]:
    parts = []
    resource = _attr(prop, "resource", None)
    if resource:
        parts.append(f"Shared resource {_resource_target_html(resource, resource_pages)}")
    resource_type = _attr(prop, "resource_type", None)
    if resource_type:
        parts.append(f"BW resource <code>{_esc(resource_type)}</code>")
    return parts


def _property_allowed_html(activity: Any, prop: Any, resource_pages: dict[str, str]) -> str:
    parts = []
    enum = _attr(prop, "enum", None) or []
    if enum:
        parts.append(_esc(", ".join(str(v) for v in enum)))
    values_from = _values_from_text(_attr(prop, "values_from", None))
    if values_from:
        parts.append(values_from)
    parts += _property_ref_parts(prop, resource_pages)
    parts += [n for n in (_columns_note(prop), _activity_filter_note(prop)) if n]
    validation = _validation_text(_attr(prop, "validation", None))
    if validation:
        parts.append(f"Validation: {validation}")
    return "; ".join(parts) if parts else "—"


def _property_required_html(prop: Any, labels: dict[str, str]) -> str:
    rule = _attr(prop, "required_when", None)
    if rule is not None:
        return _esc(_rule_words(rule, labels, "Required"))
    return "No"


def _property_type_text(prop: Any) -> str:
    # A button is not a model attribute, so it has no value type.
    if str(_attr(prop, "control", "") or "").strip().lower() == "button":
        return "—"
    return str(_attr(prop, "type", "string") or "string")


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


def _kind_text(kind: str) -> str:
    if kind in KIND_TEXT:
        return KIND_TEXT[kind]
    return (f"This activity uses the '{kind}' kind. Its behaviour follows "
            f"that kind's runtime contract in the descriptor.")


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
