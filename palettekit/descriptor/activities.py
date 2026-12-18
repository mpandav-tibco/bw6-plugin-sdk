"""Parse and validate activity entries."""

from __future__ import annotations

from pathlib import Path

from ..schema_import import import_schema_fields
from .constants import (
    ACTIVITY_KIND_ALIASES,
    ACTIVITY_KINDS,
    BUTTON_PROPERTY_CONTROLS,
    RUNTIME_VARIANTS,
    SCHEMA_MODES,
)
from .custom import _parse_custom_tabs
from .fields import _parse_fields
from .model import Activity, Field
from .properties import _parse_properties
from .property_rules import _validate_property_rules
from .validation import _icon_or_none, _require_identifier

_VARIANT_DIR = Path(__file__).resolve().parent.parent / "templates" / "variants"


def _validate_runtime_template(activity: str, value) -> str | None:
    """Reject a ``runtimeTemplate`` that selects nothing.

    The generator treats an unknown value as a template directory; with no such
    directory it emits no runtime class and still reports success.
    """
    if value is None:
        return None
    text = str(value).strip()
    if text in RUNTIME_VARIANTS:
        return text
    path = Path(text)
    if text and (path.is_dir() or (not path.is_absolute() and (_VARIANT_DIR / path).is_dir())):
        return text
    raise ValueError(
        f"activity {activity}: runtimeTemplate {text!r} is neither a built-in variant "
        f"({', '.join(RUNTIME_VARIANTS)}) nor an existing template directory")


def _normalize_activity_kind(raw_kind: object) -> object:
    if isinstance(raw_kind, str):
        return ACTIVITY_KIND_ALIASES.get(raw_kind.strip(), raw_kind)
    return raw_kind


def _activity_schema_fields(raw: dict, base_dir: Path | None, activity_name: str,
                            section: str) -> list[Field]:
    """Inline ``section`` fields, or fields imported via ``<section>Schema``.

    The ``*Schema`` reference (``{file, element|message}``) is converted to
    inline field mappings relative to the descriptor file and then parsed
    with the usual field validation, so imported fields behave exactly like
    inline ones. The two spellings are mutually exclusive.
    """
    owner = f"activity {activity_name}"
    schema_key = f"{section}Schema"
    spec = raw.get(schema_key)
    if spec is None:
        return _parse_fields(raw.get(section), xsd_only=True, owner=owner)
    if section in raw:
        raise ValueError(
            f"{owner}: '{section}' and '{schema_key}' are mutually exclusive; "
            f"use one or the other, not both ({schema_key}: {spec!r})")
    imported = import_schema_fields(
        spec, base_dir or Path("."), owner=f"{owner} {schema_key}")
    try:
        return _parse_fields(imported, xsd_only=True, owner=owner)
    except ValueError as exc:
        raise ValueError(f"{owner} {schema_key} {spec!r}: {exc}") from exc


def _parse_activity(raw: dict, base_dir: Path | None = None) -> Activity:
    name = _require_identifier(raw.get("name"), "activity name", lowercased=True)
    kind = _normalize_activity_kind(raw.get("kind", "sync"))
    schema = raw.get("schema", "inline")
    if kind not in ACTIVITY_KINDS:
        raise ValueError(f"activity {name}: kind must be one of {sorted(ACTIVITY_KINDS)}")
    if schema not in SCHEMA_MODES:
        raise ValueError(f"activity {name}: schema must be one of {sorted(SCHEMA_MODES)}")
    resource = raw.get("resource")
    if resource is not None:
        resource = _require_identifier(resource, f"activity {name} resource")
    custom_tabs = _parse_custom_tabs(raw.get("customTabs"), name)
    properties = _parse_properties(raw.get("properties") or raw.get("property"), custom_tabs)
    prop_names = {p.name for p in properties}
    for prop in properties:
        source = prop.values_from
        if source and source.property:
            if source.property not in prop_names:
                raise ValueError(f"activity {name}: property {prop.name}: valuesFrom property "
                                 f"'{source.property}' is not declared in this activity")
            if source.property == prop.name:
                raise ValueError(f"activity {name}: property {prop.name}: valuesFrom cannot reference itself")
            source_prop = next(p for p in properties if p.name == source.property)
            if source_prop.control in BUTTON_PROPERTY_CONTROLS:
                raise ValueError(
                    f"activity {name}: property {prop.name}: valuesFrom property "
                    f"'{source.property}' is a button, which has no model value "
                    "to read values from")
    documentation = raw.get("documentation", "")
    if documentation is None:
        documentation = ""
    if not isinstance(documentation, str):
        raise ValueError(f"activity {name}: documentation must be a string")
    activity_obj = Activity(
        name=name,
        description=str(raw.get("description", name)),
        documentation=documentation,
        kind=kind,
        schema=schema,
        resource=resource,
        runtime_template=_validate_runtime_template(name, raw.get("runtimeTemplate")),
        custom_tabs=custom_tabs,
        properties=properties,
        input=_activity_schema_fields(raw, base_dir, name, "input"),
        output=_activity_schema_fields(raw, base_dir, name, "output"),
        fault=_activity_schema_fields(raw, base_dir, name, "fault"),
        icon=_icon_or_none(raw, base_dir, f"activity {name}.icon"),
        abstract=bool(raw.get("abstract", False)),
        extends=(str(raw.get("extends")) if raw.get("extends") else None),
    )
    _validate_property_rules(activity_obj)
    return activity_obj
