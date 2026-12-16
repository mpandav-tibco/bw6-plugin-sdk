"""Render a self-contained HTML user guide from a loaded descriptor.

The guide is generated only from the descriptor (no screenshots, no
network): one shared stylesheet, relative links, escaped text and
deterministic output (sorted file names, LF endings, no timestamps), so
the result can be golden-tested and shipped in a palette distribution.
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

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

_FIXED_PAGES = (
    ("installation.html", "Installation"),
    ("getting-started.html", "Getting started"),
    ("error-codes.html", "Error codes"),
    ("log-levels.html", "Log levels"),
    ("troubleshooting.html", "Troubleshooting"),
)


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


def _nav(descriptor: Any) -> str:
    items = [_link("index.html", "Home")]
    items += [_link(name, label) for name, label in _FIXED_PAGES]
    items += [_link(activity_page_name(a), str(_attr(a, "name", "activity")))
              for a in _activities(descriptor)]
    items += [_link(resource_page_name(r),
                    str(_attr(r, "display_name", "") or _attr(r, "name", "resource")))
              for r in _resources(descriptor)]
    lis = "".join(f"<li>{item}</li>" for item in items)
    return f'<nav aria-label="Guide pages"><ul>{lis}</ul></nav>'


def _page(descriptor: Any, title: str, body: str) -> str:
    name = _esc(_display_name(descriptor))
    lines = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_esc(title)} | {name}</title>",
        '<link rel="stylesheet" href="style.css">',
        "</head>",
        "<body>",
        "<header>",
        f'<p><a href="index.html">{name}</a> user guide</p>',
        _nav(descriptor),
        "</header>",
        "<main>",
        body,
        "</main>",
        "<footer><p>Generated by PaletteKit from the palette descriptor. "
        'See <a href="index.html">the guide home page</a>.</p></footer>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines) + "\n"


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


def _property_rows(activity: Any, props: list, resource_pages: dict[str, str]) -> list[str]:
    labels = {str(_attr(p, "name", "")): str(_attr(p, "label", "") or _attr(p, "name", ""))
              for p in props}
    rows = []
    for prop in props:
        rules = _rules_text(prop, labels)
        module = "Yes" if bool(_attr(prop, "module_property", True)) else "No"
        rows.append(_row([
            _text(_attr(prop, "label", "") or _attr(prop, "name", "")),
            f"<code>{_esc(_attr(prop, 'name', ''))}</code>",
            _text(_property_type_text(prop)),
            _text(_property_control(activity, prop)),
            _text(_attr(prop, "default", "")),
            _property_required_html(prop, labels),
            _text(_attr(prop, "tooltip", "")),
            _property_allowed_html(activity, prop, resource_pages),
            _text("; ".join(rules)),
            module,
        ]))
    return rows


def _property_table(activity: Any, props: list, resource_pages: dict[str, str],
                    heading: str, empty_text: str) -> str:
    parts = [f"<h2>{_esc(heading)}</h2>"]
    if not props:
        parts.append(f"<p>{_esc(empty_text)}</p>")
        return "\n".join(parts)
    rows = _property_rows(activity, props, resource_pages)
    parts.append(_table(
        ["Label", "Name", "Type", "Control", "Default", "Required", "Tooltip",
         "Allowed values", "Rules", "Module property"],
        rows, caption=heading))
    return "\n".join(parts)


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


def _kind_text(kind: str) -> str:
    if kind in KIND_TEXT:
        return KIND_TEXT[kind]
    return (f"This activity uses the '{kind}' kind. Its behaviour follows "
            f"that kind's runtime contract in the descriptor.")


def _prop_ref_paragraph(prop: Any, resource_pages: dict[str, str]) -> str:
    target_name = _attr(prop, "resource", None) or _attr(prop, "resource_type", None)
    target = _resource_target_html(target_name, resource_pages)
    return (f"<p>Property <code>{_esc(_attr(prop, 'name', ''))}</code> "
            f"references {target}.</p>")


def _binding_html(activity: Any, resource_pages: dict[str, str]) -> str:
    parts = ["<h2>Shared-resource binding</h2>"]
    resource = _attr(activity, "resource", None)
    if resource:
        target = _resource_target_html(resource, resource_pages)
        parts.append(f"<p>This activity binds the shared resource {target}. "
                     "Create and configure that resource in the BW application "
                     "before running a process that uses this activity.</p>")
    prop_refs = [p for p in (_attr(activity, "properties", []) or [])
                 if _attr(p, "resource", None) or _attr(p, "resource_type", None)]
    parts += [_prop_ref_paragraph(p, resource_pages) for p in prop_refs]
    if not resource and not prop_refs:
        parts.append("<p>This activity does not bind a shared resource in the descriptor.</p>")
    return "\n".join(parts)


def _description_section(activity: Any) -> list[str]:
    description = str(_attr(activity, "description", "") or "")
    documentation = str(_attr(activity, "documentation", "") or "")
    parts = ["<h2>Description</h2>",
             _paragraphs(description) if description.strip()
             else "<p>No description is provided.</p>"]
    if documentation.strip():
        parts += ["<h2>Longer description</h2>", _paragraphs(documentation)]
    return parts


def _kind_section(activity: Any) -> list[str]:
    kind = str(_attr(activity, "kind", "sync") or "sync")
    return ["<h2>Kind</h2>",
            f"<p><strong>{_esc(kind)}</strong> — {_esc(_kind_text(kind))}</p>"]


def _schema_mode_note(activity: Any) -> str:
    schema_mode = str(_attr(activity, "schema", "") or "")
    if schema_mode == "dynamic":
        return ("<p>Schema mode <strong>dynamic</strong>: the input and output "
                "elements are selected at design time in the Input/Output "
                "Editor; the runtime activity honours the selected element.</p>")
    if schema_mode == "inline":
        return ("<p>Schema mode <strong>inline</strong>: the input, output and "
                "fault fields below are the activity schema.</p>")
    return ""


def _input_empty_text(activity: Any) -> str:
    if str(_attr(activity, "kind", "") or "") == "starter":
        return ("Starter activities have no input: the activity emits its "
                "output as the event payload.")
    return "No input fields are declared for this activity."


def _property_tabs_sections(activity: Any, props: list,
                            resource_pages: dict[str, str]) -> list[str]:
    sections = []
    for tab, heading in (("general", "General tab"), ("advanced", "Advanced tab")):
        tab_props = [p for p in props if _tab_of(p) == tab]
        empty = f"No properties are declared on the {heading}."
        sections.append(_property_table(activity, tab_props, resource_pages, heading, empty))
    for tab in _custom_tabs(activity):
        tab_name = str(_attr(tab, "name", "") or "")
        label = str(_attr(tab, "label", "") or tab_name)
        heading = f"{label} tab"
        tab_props = [p for p in props if _tab_of(p) == tab_name]
        name = str(_attr(activity, "name", "Activity"))
        empty = (f"No properties are declared on the {heading}; its section class "
                 f"{name}{tab_name}Section is hand-written under logic/design/.")
        sections.append(_property_table(activity, tab_props, resource_pages, heading, empty))
    return sections


def _extends_note(entry: Any, noun: str) -> str:
    parent = str(_attr(entry, "extends", "") or "")
    if not parent:
        return ""
    return (f"<p>Inheritance: this {noun} extends <code>{_esc(parent)}</code>; "
            "properties and fields inherited from it are shown below as its own.</p>")


def _custom_tabs_note(activity: Any) -> str:
    custom_tabs = _custom_tabs(activity)
    if not custom_tabs:
        return ""
    labels = ", ".join(str(_attr(t, "label", "") or _attr(t, "name", "")) for t in custom_tabs)
    return (f"<p>Custom tabs ({_esc(labels)}) are hand-written sections "
            "under <code>logic/design/</code>; their properties are model "
            "attributes bound by those section classes.</p>")


def _activity_body(descriptor: Any, activity: Any, resource_pages: dict[str, str]) -> str:
    name = str(_attr(activity, "name", "Activity"))
    props = list(_attr(activity, "properties", []) or [])
    parts = [f"<h1>{_esc(name)}</h1>"]
    parts += _description_section(activity)
    parts += _kind_section(activity)
    note = _schema_mode_note(activity)
    if note:
        parts.append(note)
    parts.append("<p>Properties are shown on the General and Advanced tabs of the "
                 "activity editor. A property whose label carries a requiredWhen "
                 "rule shows an asterisk in Studio while the rule matches.</p>")
    parts.append(_custom_tabs_note(activity))
    parts.append(_extends_note(activity, "activity"))
    parts += _property_tabs_sections(activity, props, resource_pages)
    parts.append(_schema_section("Input", list(_attr(activity, "input", []) or []),
                                 _input_empty_text(activity)))
    parts.append(_schema_section("Output", list(_attr(activity, "output", []) or []),
                                 "No output fields are declared for this activity."))
    parts.append(_schema_section("Fault", list(_attr(activity, "fault", []) or []),
                                 "No fault fields are declared for this activity."))
    parts.append(_binding_html(activity, resource_pages))
    return "\n".join(p for p in parts if p)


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


_GUIDE_PAGES = (
    ("installation.html", "Installation", "Install, verify and uninstall the palette."),
    ("getting-started.html", "Getting started", "Create a BW application and use an activity."),
    ("error-codes.html", "Error codes", "Message codes the generated palette can raise."),
    ("log-levels.html", "Log levels", "How the palette logs and how to raise the level."),
    ("troubleshooting.html", "Troubleshooting", "Fix common installation and setup problems."),
)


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


def _is_http_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _installation_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    name = str(_attr(palette, "name", ""))
    lower = name.lower()
    version = str(_attr(palette, "version", "") or "")
    package = str(_attr(palette, "package", "") or "")
    display = _display_name(descriptor)
    bw_home = _esc("<BW_HOME>")
    palette_dst = f"{bw_home}/bw/palettes/{_esc(lower)}/{_esc(version)}/"
    link_path = f"{bw_home}/bw/&lt;bw-version&gt;/ext/palettes/{_esc(package)}.{_esc(lower)}.link"
    parts = [
        "<h1>Installation</h1>",
        "<h2>Before you install</h2>",
        "<p>You need BusinessWorks 6 (BW6) with Business Studio installed, and "
        "PaletteKit available on the <code>PATH</code> (or run it from the "
        "PaletteKit checkout with <code>python bin/palettekit</code>).</p>",
        "<h2>Install with PaletteKit</h2>",
        "<ol>",
        "<li>Build the palette. This also writes this guide into "
        "<code>dist/palette/" + _esc(version) + "/doc/</code> (skip it with "
        "<code>--no-docs</code>) and, unless <code>--no-install</code> is given, "
        "installs it:</li>",
        "</ol>",
        f"<pre><code>palettekit build -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<ol>",
        "<li>If you built with <code>--no-install</code>, install explicitly:</li>",
        "</ol>",
        f"<pre><code>palettekit install -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p>Installing copies the palette to "
        f"<code>{palette_dst}</code>, writes the palette link file "
        f"<code>{link_path}</code> (with <code>type=bw6</code> and "
        "<code>layout=bw6ext</code>), installs the design and model features "
        "into Studio with the p2 director, refreshes Studio's runtime target "
        "and writes <code>install-report.json</code> next to the palette. "
        "Installing a new version first removes the previous version's "
        "features from Studio.</p>",
        f"<p>Restart Business Studio after installing. The palette appears as "
        f"the <strong>{_esc(display)}</strong> drawer in the palette view.</p>",
        "<h2>Install manually from the distribution</h2>",
        "<ol>",
        f"<li>Copy the palette folder (the <code>{_esc(version)}/</code> folder "
        f"inside <code>palette/</code> in the distribution zip) to "
        f"<code>{palette_dst}</code>.</li>",
        f"<li>Create the link file <code>{link_path}</code> containing:</li>",
        "</ol>",
        f"<pre><code>name={_esc(display)}\ntype=bw6\nlayout=bw6ext\nlocation=file:{palette_dst}</code></pre>",
        "<ol>",
        "<li>Install the design features published in the palette's "
        "<code>p2repos/</code> folder into Business Studio with the p2 "
        "director (the feature-group ids are listed in "
        "<code>p2repos/content.xml</code>), or simply run "
        "<code>palettekit install</code> as above.</li>",
        "<li>Restart Business Studio.</li>",
        "</ol>",
        "<h2>Verify the installation</h2>",
        f"<pre><code>palettekit doctor --bw-home {bw_home}\n"
        f"palettekit repair -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p><code>doctor</code> checks the BW installation; <code>repair</code> "
        "restores missing palette files, the link file or Studio features. "
        "See the troubleshooting page.</p>",
        "<h2>Uninstall</h2>",
        f"<pre><code>palettekit uninstall -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p>Uninstalling removes the Studio features and the link file. Add "
        "<code>--purge</code> to also delete the palette files under "
        f"<code>{bw_home}/bw/palettes/{_esc(lower)}/</code>. To uninstall "
        "manually, remove the features with the p2 director, delete the link "
        f"file <code>{link_path}</code>, delete the palette folder if you "
        "installing nothing else from it, and restart Business Studio.</p>",
        "<h2>Upgrade</h2>",
        "<p>Build the new version and install it. The installer removes the "
        "previous version's Studio features first, so only the new version "
        "remains installed; the link file is repointed at the new folder.</p>",
    ]
    return "\n".join(parts)


def _getting_started_body(descriptor: Any) -> str:
    display = _display_name(descriptor)
    parts = [
        "<h1>Getting started</h1>",
        "<p>A typical flow: create a BW application, add an activity from this "
        "palette to a process, configure it, bind a shared resource if the "
        "activity needs one, then run or debug the process.</p>",
        "<h2>1. Create the BW application</h2>",
        "<ol>",
        "<li>In Business Studio, create a new BW application (a module plus "
        "its <code>.application</code> project).</li>",
        "<li>Create a process in the module.</li>",
        f"<li>Open the <strong>{_esc(display)}</strong> palette drawer. If it is "
        "missing, see the installation and troubleshooting pages.</li>",
        "</ol>",
        "<h2>2. Add and configure an activity</h2>",
        "<ol>",
        "<li>Drag the activity onto the process canvas (a starter activity "
        "starts the process; the others run inside it).</li>",
        "<li>Open the activity and set its General and Advanced properties. "
        "See the activity page for every property, its default and any "
        "conditional rules.</li>",
        "<li>Map the activity input from the preceding flow (starter "
        "activities have no input), then run or debug the process.</li>",
        "</ol>",
    ]
    resources = _resources(descriptor)
    if resources:
        parts.append("<h2>3. Create a shared resource</h2>")
        parts.append("<p>If an activity binds a shared resource, create that "
                     "resource in the BW application before running:</p><ol>")
        for resource in resources:
            rname = str(_attr(resource, "name", ""))
            rdisplay = str(_attr(resource, "display_name", "") or rname)
            parts.append(f"<li>Create a <strong>{_esc(rdisplay)}</strong> shared "
                         f"resource and set its fields (see "
                         f"{_link(resource_page_name(resource), 'the resource guide')}), "
                         "then select it in the activity's resource property.</li>")
        parts.append("</ol>")
    parts.append("<h2>Activities in this palette</h2>")
    rows = []
    for activity in _activities(descriptor):
        rows.append(_row([
            f"<code>{_esc(_attr(activity, 'name', ''))}</code>",
            _text(_attr(activity, "kind", "sync")),
            _text(_attr(activity, "description", "")),
            _link(activity_page_name(activity), "Open guide"),
        ]))
    parts.append(_table(["Activity", "Kind", "Description", "Guide"], rows,
                        caption="Activities"))
    parts.append("<p>To export the application for deployment, use Studio's "
                 "export (EAR) on the <code>.application</code> project.</p>")
    return "\n".join(parts)


def _error_codes_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    upper = str(_attr(palette, "name", "")).upper()
    rows = [_row([
        f"<code>BW-{_esc(upper)}-100001</code>",
        "<code>PARAMETER_NOT_SPECIFIED</code>",
        "<p>The {0} is empty.</p>",
        "<p>Design-time validation: a general property has no value and is not "
        "bound to a module property. Set the property on the activity "
        "(General tab) or bind it to a module property.</p>",
    ])]
    parts = [
        "<h1>Error codes</h1>",
        "<p>Codes the generated palette itself can raise. Custom activity "
        "logic (in <code>logic/</code>) may throw its own faults, which are "
        "not listed here.</p>",
        _table(["Code", "Constant", "Message", "Meaning"], rows,
               caption="Generated message codes"),
        "<h2>Message bundle keys</h2>",
        "<p>The generated model bundle ships a <code>messages.properties</code> "
        "with these keys:</p>",
    ]
    message_rows = [
        _row(["<code>PALETTE_PARAMETER_VALUE_INVALID</code>", "<p>The {0} is empty.</p>"]),
        _row(["<code>JAVATOJSON_JAVACLASSRESOURCE</code>", _text("Label")]),
        _row(["<code>JAVATOJSON_JAVACLASSRESOURCE_TOOLTIP</code>", _text("Tooltip")]),
    ]
    parts.append(_table(["Key", "Text"], message_rows, caption="messages.properties keys"))
    fault_links = ", ".join(_link(activity_page_name(a), str(_attr(a, "name", "")))
                            for a in _activities(descriptor))
    parts.append("<h2>Runtime activity faults</h2>")
    parts.append("<p>When activity logic throws, the fault delivered to the "
                 "process carries the exception message and the activity's "
                 "fault fields (see the activity pages: " + fault_links + "). "
                 "There is no additional palette-wide runtime code list.</p>")
    return "\n".join(parts)


def _log_levels_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    upper = str(_attr(palette, "name", "")).upper()
    logger_name = f"{upper}PluginLogger"
    levels = [
        ("Trace", "trace", "Finest-grained diagnostic detail."),
        ("Debug", "debug", "Development diagnostics, including payloads when the activity enables them."),
        ("Info", "info", "Normal operational messages."),
        ("Warn", "warn", "Recoverable problems that still let the activity finish."),
        ("Error", "error", "Failures that stop the activity or process step."),
    ]
    rows = [_row([_text(level), f"<code>{_esc(method)}(...)</code>", _text(meaning)])
            for level, method, meaning in levels]
    parts = [
        "<h1>Log levels</h1>",
        f"<p>The generated runtime logs through <code>{_esc(logger_name)}</code>, "
        "a thin wrapper around the BW activity logger. Each method first "
        "checks whether its level is enabled (for example "
        "<code>isDebugEnabled()</code>), so callers do not pay for messages "
        "that are filtered out. The palette does not set its own level: the "
        "BW runtime logging configuration for the application decides.</p>",
        _table(["Level", "Generated method", "Used for"], rows,
               caption="Levels offered by the generated logger"),
        "<h2>Raise the level</h2>",
        "<ol>",
        "<li>Open the BW application's logging configuration in Business "
        "Studio (or the engine configuration when running headlessly).</li>",
        "<li>Raise the level for this palette's activity logger to "
        "<strong>Debug</strong> or <strong>Trace</strong> while reproducing "
        "the problem.</li>",
        "<li>Redeploy or restart the application so the new level takes "
        "effect, then run the process again.</li>",
        "<li>Lower the level again when you are done; trace and debug can be "
        "voluminous.</li>",
        "</ol>",
        "<p>Activity logic in <code>logic/</code> can log through the same "
        "activity logger it receives from BW (for example it can check "
        "whether debug is enabled before building a payload message).</p>",
    ]
    return "\n".join(parts)


def _troubleshooting_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    lower = str(_attr(palette, "name", "")).lower()
    display = _display_name(descriptor)
    bw_home = _esc("<BW_HOME>")
    rows = [
        _row([
            f"<p>The <strong>{_esc(display)}</strong> palette does not appear in Studio</p>",
            f"<p>Restart Business Studio after installing. Then run "
            f"<code>palettekit doctor --bw-home {bw_home}</code> and "
            f"<code>palettekit repair -d palette.yaml --bw-home {bw_home}</code>. "
            f"Check that <code>{bw_home}/bw/palettes/{_esc(lower)}/</code> exists "
            f"and the link file under <code>{bw_home}/bw/&lt;bw-version&gt;/ext/palettes/</code> "
            f"points at it.</p>",
        ]),
        _row([
            "<p>Validation says a parameter is empty "
            f"(<code>BW-{_esc(str(_attr(palette, 'name', '')).upper())}-100001</code>)</p>",
            "<p>Set the named property on the activity's General tab, or bind "
            "it to a module property. See the error codes page.</p>",
        ]),
        _row([
            "<p>A shared resource cannot be resolved at runtime</p>",
            "<p>Create and configure the shared resource in the BW "
            f"application first, then select it on the activity. See "
            f"{_link('getting-started.html', 'Getting started')} and the "
            "per-resource pages.</p>",
        ]),
        _row([
            "<p>Installation failed or Studio shows a stale palette version</p>",
            f"<p>Read <code>{bw_home}/bw/palettes/{_esc(lower)}/install-report.json</code>, "
            f"then run <code>palettekit repair -d palette.yaml --bw-home {bw_home} --json</code>. "
            "If repair cannot finish, rebuild and reinstall "
            "(<code>palettekit build</code> then <code>palettekit install</code>) "
            "and restart Studio.</p>",
        ]),
        _row([
            "<p>Generated docs look out of date</p>",
            "<p>Regenerate them with <code>palettekit docs -d palette.yaml</code> "
            "or rebuild the palette without <code>--no-docs</code>.</p>",
        ]),
    ]
    return "\n".join([
        "<h1>Troubleshooting</h1>",
        "<p>Start with the two PaletteKit checks:</p>",
        f"<pre><code>palettekit doctor --bw-home {bw_home}\n"
        f"palettekit repair -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p><code>doctor</code> checks the BW installation (JRE, javac, p2 "
        "director). <code>repair</code> checks this palette's files, link "
        "file and Studio features, restores what it can from the build "
        "output and reports <code>manual_repair_required</code> when it "
        "cannot. Use <code>--json</code> on either command for automation.</p>",
        _table(["Problem", "What to try"], rows, caption="Common problems"),
    ])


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
