"""Property metadata: controls, allowed values and the property tables."""

from __future__ import annotations

from typing import Any

from ._common import _attr, _esc, _text
from ._fields import _activity_filter_note, _columns_note
from ._markdown import _link, _row, _table
from ._rules import _rule_words, _rules_text, _validation_text, _values_from_text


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
