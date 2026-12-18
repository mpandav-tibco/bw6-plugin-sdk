"""Parse and validate input/output/fault/shared-resource fields."""

from __future__ import annotations

from .constants import FIELD_TYPES
from .model import Field
from .validation import (
    _parse_rule,
    _parse_visible_when,
    _require_identifier,
    _validate_resource_reference,
)


def _register_field_name(name: str, seen: set[str], *, xsd_only: bool) -> None:
    if name in seen:
        raise ValueError(f"duplicate field name '{name}'")
    if xsd_only:
        # Typed activity logic exposes each field as getX()/setX().
        clash = next((o for o in seen if o[:1].upper() + o[1:] == name[:1].upper() + name[1:]), None)
        if clash:
            raise ValueError(f"fields '{clash}' and '{name}' would both become the Java accessor "
                             f"get{name[:1].upper() + name[1:]}(); rename one so they differ by "
                             "more than the case of the first letter")
    seen.add(name)


def _validate_field_type(item: dict, name: str) -> str:
    ftype = item.get("type", "string")
    if ftype not in FIELD_TYPES:
        raise ValueError(f"field {name}: unsupported type '{ftype}'")
    if item.get("enum") and ftype != "string":
        raise ValueError(f"field {name}: enum is only supported for string fields")
    return ftype


def _validate_field_item(item: dict, name: str, *, xsd_only: bool) -> tuple[str | None, str]:
    item_name = item.get("itemName")
    if item_name is not None:
        item_name = _require_identifier(item_name, f"field {name} itemName",
                                        allow_reserved=xsd_only)
    item_type = item.get("itemType", "string")
    if (item_type not in FIELD_TYPES or item_type in {"object", "array"}) \
            and item.get("itemType") is not None:
        raise ValueError(f"field {name}: unsupported itemType '{item_type}'")
    return item_name, item_type


def _validate_array_nested_fields(name: str, ftype: str, nested: list[Field], item: dict) -> None:
    if ftype == "array" and nested and item.get("itemType"):
        raise ValueError(f"field {name}: array with nested fields cannot also set itemType")


def _field_resource_reference(item: dict, label: str) -> tuple[str | None, str]:
    raw_type = item.get("resourceType") or item.get("resource_type") or item.get("qname")
    resource_type = str(raw_type) if raw_type else None
    extension = str(item.get("resourceFileExtension") or "").strip()
    _validate_resource_reference(label, resource_type, extension)
    return resource_type, extension


def _field_columns(item: dict) -> list[dict]:
    return [dict(c) for c in (item.get("columns") or []) if isinstance(c, dict)]


def _field_group(item: dict) -> dict | None:
    group = item.get("group")
    if not group:
        return None
    if isinstance(group, dict):
        return dict(group)
    return {"name": str(group)}


def _mapping_or_none(value: object) -> dict | None:
    return dict(value) if isinstance(value, dict) else None


def _build_field(item: dict, *, name: str, ftype: str, item_name: str | None,
                 item_type: str, nested: list[Field], resource_type: str | None,
                 resource_extension: str, label: str) -> Field:
    return Field(
        name=name,
        type=ftype,
        optional=bool(item.get("optional", False)),
        fields=nested,
        item_name=item_name,
        item_type=item_type,
        enum=list(item.get("enum") or []),
        module_property=bool(item.get("moduleProperty", item.get("module_property", True))),
        default=str(item.get("default", "")),
        label=str(item.get("label", name)),
        tooltip=str(item.get("tooltip", "")),
        section=str(item.get("section", "General")),
        control=(str(item.get("control")).lower().strip() if item.get("control") else None),
        resource_type=resource_type,
        resource_file_extension=resource_extension,
        resource_viewer=str(item.get("resourceViewer", "resource")),
        value_map=_mapping_or_none(item.get("valueMap")),
        hidden=bool(item.get("hidden", False)),
        placeholder=str(item.get("placeholder", "")),
        visible_when=_parse_visible_when(item, label),
        enabled_when=_parse_rule(
            item.get("enabledWhen") or item.get("enabled_when"), f"{label} enabledWhen"),
        required_when=_parse_rule(
            item.get("requiredWhen") or item.get("required_when"), f"{label} requiredWhen"),
        validation=_mapping_or_none(item.get("validation")),
        read_only=bool(item.get("readOnly", False)),
        priority=(int(item.get("priority", 0) or 0)),
        columns=_field_columns(item),
        group=_field_group(item),
    )


def _parse_fields(raw: list | None, *, xsd_only: bool = False, owner: str = "") -> list[Field]:
    out: list[Field] = []
    seen: set[str] = set()
    for item in raw or []:
        name = _require_identifier(item.get("name"), "field name", allow_reserved=xsd_only)
        label = f"{owner}: field {name}" if owner else f"field {name}"
        _register_field_name(name, seen, xsd_only=xsd_only)
        ftype = _validate_field_type(item, name)
        item_name, item_type = _validate_field_item(item, name, xsd_only=xsd_only)
        nested = _parse_fields(item.get("fields"), xsd_only=xsd_only, owner=owner)
        # An empty object is allowed; generator/schema will emit empty sequence.
        _validate_array_nested_fields(name, ftype, nested, item)
        resource_type, resource_extension = _field_resource_reference(item, label)
        out.append(_build_field(
            item, name=name, ftype=ftype, item_name=item_name, item_type=item_type,
            nested=nested, resource_type=resource_type,
            resource_extension=resource_extension, label=label))
    return out
