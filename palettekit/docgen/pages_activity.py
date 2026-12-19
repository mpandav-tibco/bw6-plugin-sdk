"""Activity and schema page builders for the generated user guide."""
from __future__ import annotations

from typing import Any

from .metadata import (
    _attr,
    _custom_tabs,
    _esc,
    _flatten_fields,
    _kind_text,
    _property_allowed_html,
    _property_control,
    _property_required_html,
    _property_type_text,
    _resource_target_html,
    _rules_text,
    _schema_notes,
    _tab_of,
)
from .primitives import _paragraphs, _row, _table, _text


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
