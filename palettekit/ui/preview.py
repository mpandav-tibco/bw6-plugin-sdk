"""Descriptor preview helpers approximating the Studio UI."""
from __future__ import annotations

from typing import Any

from ..descriptor import alias_value


def _control_for(field: dict) -> str:
    if field.get("resourceType"):
        return "resource reference"
    control = str(field.get("control") or "").lower()
    if control == "keyvalue":
        return "key/value table"
    if field.get("enum"):
        return "combo"
    ftype = str(field.get("type") or "string")
    if ftype in ("boolean", "bool"):
        return "checkbox"
    if ftype in ("int", "integer", "short", "long"):
        return "spinner"
    if ftype == "password":
        return "password"
    if ftype == "file" or control == "file":
        return "file + browse"
    if ftype == "array":
        return "table"
    return "text"


def _preview_shared_resource_field(f: dict) -> dict:
    return {
        "name": str(f.get("name") or ""),
        "label": str(f.get("label") or f.get("name") or ""),
        "type": str(f.get("type") or "string"),
        "control": _control_for(f),
        "default": str(f.get("default") if f.get("default") is not None else ""),
        "enum": [str(v) for v in f.get("enum") or []],
        "moduleProperty": bool(f.get("moduleProperty", True)),
        "optional": bool(f.get("optional")),
        "visibleWhen": alias_value(
            f, "visibleWhen", "visible_when", "showWhen", "show_when", "shownWhen"),
        "enabledWhen": f.get("enabledWhen"),
        "requiredWhen": f.get("requiredWhen"),
        "readOnly": bool(f.get("readOnly")),
        "placeholder": f.get("placeholder"),
        "group": f.get("group"),
    }


def _preview_shared_resource_sections(fields: Any) -> list[dict]:
    sections: list[dict] = []
    by_name: dict[str, dict] = {}
    for f in fields or []:
        if not isinstance(f, dict) or f.get("hidden"):
            continue
        sec = str(f.get("section") or "General")
        if sec not in by_name:
            by_name[sec] = {"name": sec, "fields": []}
            sections.append(by_name[sec])
        by_name[sec]["fields"].append(_preview_shared_resource_field(f))
    return sections


def _add_inheritance_preview(preview: dict, entry: dict) -> dict:
    if entry.get("abstract"):
        preview["abstract"] = True
    if entry.get("extends"):
        preview["extends"] = entry.get("extends")
    return preview


def _preview_shared_resource(sr: dict) -> dict:
    return _add_inheritance_preview({
        "name": sr.get("name"),
        "displayName": alias_value(sr, "displayName", "display_name") or sr.get("name"),
        "sections": _preview_shared_resource_sections(sr.get("fields")),
    }, sr)


def _preview_activity_fields(act: dict, key: str) -> list[dict]:
    out = []
    for x in act.get(key) or []:
        if not isinstance(x, dict):
            continue
        out.append({
            "name": str(x.get("name") or ""),
            "type": str(x.get("type") or "string"),
            "optional": bool(x.get("optional")),
            "enum": [str(v) for v in x.get("enum") or []],
            "moduleProperty": bool(x.get("moduleProperty", True)),
        })
    return out


def _preview_activity_property(x: dict) -> dict:
    control = str(x.get("control") or "")
    # Controls bound manually (datetime, table, activityReference, radio)
    # default to no module property in the descriptor; mirror that here.
    # A button has no model value at all, so it is never a module property.
    module_property = x.get("moduleProperty")
    if module_property is None:
        module_property = control.lower() not in (
            "datetime", "table", "activityreference", "radio", "button")
    return {
        "name": str(x.get("name") or ""),
        "label": str(x.get("label") or x.get("name") or ""),
        "type": str(x.get("type") or "string"),
        "tab": str(x.get("tab") or "general"),
        "control": control,
        "enum": [str(v) for v in x.get("enum") or []],
        "valuesFrom": x.get("valuesFrom"),
        "validation": x.get("validation"),
        "moduleProperty": bool(module_property),
        "columns": x.get("columns"),
        "activityFilter": x.get("activityFilter"),
    }


def _preview_activity_properties(act: dict) -> list[dict]:
    properties = []
    for x in act.get("properties") or []:
        if isinstance(x, dict):
            properties.append(_preview_activity_property(x))
    return properties


def _preview_schema_ref(act: dict, sub: str) -> dict | None:
    """The imported-schema reference of one section, for display only.

    The YAML model keeps the ``*Schema`` key untouched (the designer never
    inlines the imported fields), so the preview carries the reference
    alongside the (then empty) inline field list.
    """
    ref = act.get(f"{sub}Schema")
    if not isinstance(ref, dict):
        return None
    out = {key: str(ref[key]) for key in ("file", "element", "message")
           if ref.get(key) is not None}
    return out or None


def _add_schema_refs(preview: dict, act: dict) -> None:
    for sub in ("input", "output", "fault"):
        ref = _preview_schema_ref(act, sub)
        if ref is not None:
            preview[f"{sub}Schema"] = ref


def _preview_activity(act: dict) -> dict:
    preview = {
        "name": act.get("name"),
        "kind": act.get("kind") or "sync",
        "input": _preview_activity_fields(act, "input"),
        "output": _preview_activity_fields(act, "output"),
        "fault": _preview_activity_fields(act, "fault"),
        "properties": _preview_activity_properties(act),
    }
    _add_schema_refs(preview, act)
    custom_tabs = [
        {"name": str(t.get("name") or ""), "label": str(t.get("label") or t.get("name") or "")}
        for t in act.get("customTabs") or [] if isinstance(t, dict)
    ]
    if custom_tabs:
        preview["customTabs"] = custom_tabs
    return _add_inheritance_preview(preview, act)


def preview_structure(model: dict) -> dict:
    """Approximate the Studio UI the descriptor would generate."""
    raw_palette = model.get("palette")
    palette = raw_palette if isinstance(raw_palette, dict) else {}
    preview: dict = {
        "palette": alias_value(palette, "displayName", "display_name")
        or palette.get("name") or "Palette",
        "sharedResources": [],
        "activities": [],
    }
    for sr in model.get("sharedResources") or []:
        if isinstance(sr, dict):
            preview["sharedResources"].append(_preview_shared_resource(sr))
    for act in model.get("activities") or []:
        if isinstance(act, dict):
            preview["activities"].append(_preview_activity(act))
    return preview
