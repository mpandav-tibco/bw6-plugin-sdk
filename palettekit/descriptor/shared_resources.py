"""Parse and validate shared-resource entries."""

from __future__ import annotations

import re
from pathlib import Path

from .custom import _parse_custom_sections, _parse_test_connection
from .fields import _parse_fields
from .model import Field, SharedResource
from .validation import _icon_or_none, _require_identifier, alias_value


def _generated_section_class(resource_name: str, section_name: str) -> str:
    """Class the SR section generator derives for a field ``section`` value.

    Mirrors ``palettekit/sharedresource/sections.py``: ``General`` becomes
    ``<Resource>MainSection``, anything else ``<Resource><Section>Section``
    with non-alphanumerics stripped.
    """
    sec_id = re.sub(r"[^A-Za-z0-9]+", "", section_name)
    sec_id = sec_id[:1].upper() + sec_id[1:] if sec_id else "General"
    if sec_id.lower() == "general":
        return f"{resource_name}MainSection"
    return f"{resource_name}{sec_id}Section"


def _validate_custom_section_clashes(resource: SharedResource) -> None:
    """Reject custom sections whose class the generator would also emit.

    A field whose ``section`` exactly names a custom section is model-only
    (no generated class). Every other generated section class -- the main
    section, scalar sections and array-table sections -- is reserved.
    """
    custom_names = {s.name for s in resource.custom_sections}
    generated = {f"{resource.name}MainSection".lower()}
    for f in resource.fields:
        if f.section in custom_names:
            continue
        if f.type == "array" and f.fields:
            table_class = f"{resource.name}{f.name[:1].upper() + f.name[1:]}Section"
            generated.add(table_class.lower())
            continue
        generated.add(_generated_section_class(resource.name, f.section).lower())
    for section in resource.custom_sections:
        cls = f"{resource.name}{section.name}Section"
        if cls.lower() in generated:
            raise ValueError(
                f"shared resource {resource.name}: custom section '{section.name}' "
                f"clashes with generated section class '{cls}'; choose another name "
                "(a field section with that name is already generated)")
    _validate_test_connection_clash(resource, generated)


def _validate_test_connection_clash(resource: SharedResource, generated: set[str]) -> None:
    """The generated test-connection section class must not collide."""
    if not getattr(resource, "test_connection", None):
        return
    cls = f"{resource.name}TestConnectionSection"
    custom = {f"{resource.name}{s.name}Section".lower()
              for s in resource.custom_sections}
    if cls.lower() in generated or cls.lower() in custom:
        raise ValueError(
            f"shared resource {resource.name}: testConnection section class "
            f"'{cls}' clashes with a generated or custom section class; "
            "rename the conflicting section")


def _validate_test_connection_fields(resource: SharedResource) -> None:
    """A test button is pointless without fields to test against."""
    if getattr(resource, "test_connection", None) and not resource.fields:
        raise ValueError(
            f"shared resource {resource.name}: testConnection requires at "
            "least one field (there is nothing to test without fields)")


def _validate_shared_resource_rules(resource: SharedResource) -> None:
    """Reject conditional rules the design generator would silently ignore.

    Rules are generated per form section, for top-level fields that are
    actually rendered. A rule pointing at a field in another section (or at a
    hidden/unknown field) never reaches the generated Java.
    """
    custom_names = {s.name for s in resource.custom_sections}
    rendered: dict[str, Field] = {}
    top_level: dict[str, Field] = {}
    for f in resource.fields:
        top_level[f.name] = f
        if getattr(f, "hidden", False):
            continue
        if f.section in custom_names:
            continue  # model-only: no generated control renders it
        if f.type == "array" and f.fields:
            continue  # rendered as a table, not as a form field
        rendered[f.name] = f

    def section(f: Field) -> str:
        return str(getattr(f, "section", "General") or "General")

    def check(f: Field, path: str, *, top: bool = True) -> None:
        for label, attr in (("visibleWhen", "visible_when"),
                            ("enabledWhen", "enabled_when"),
                            ("requiredWhen", "required_when")):
            rule = getattr(f, attr, None)
            if not rule:
                continue
            if top and f.section in custom_names:
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' declares {label} but is "
                    f"in custom section '{f.section}'; conditional rules are not generated "
                    "for custom sections (implement them in your hand-written section class)")
            if rendered.get(f.name) is not f:
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' declares {label} but is "
                    "not rendered (hidden, nested or an array-of-objects table); conditional "
                    "rules only apply to visible top-level fields")
            target = rendered.get(rule.field)
            if target is None:
                referenced = top_level.get(rule.field)
                if referenced is not None and referenced.section in custom_names:
                    raise ValueError(
                        f"shared resource {resource.name}: field '{path}' {label} references "
                        f"field '{rule.field}' in custom section '{referenced.section}'; "
                        "conditional rules cannot reference a custom-section field")
                hidden = referenced
                if hidden is not None and getattr(hidden, "hidden", False):
                    raise ValueError(
                        f"shared resource {resource.name}: field '{path}' {label} references "
                        f"field '{rule.field}', which is hidden; hidden fields cannot drive "
                        "conditional rules")
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' {label} references "
                    f"unknown field '{rule.field}'")
            if section(target) != section(f):
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' {label} references "
                    f"field '{rule.field}' in section '{section(target)}', but '{path}' is in "
                    f"section '{section(f)}'; conditional rules can only reference a field in "
                    "the same section")
            if getattr(target, "resource_type", None) or getattr(target, "control", None) == "keyvalue":
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' {label} references "
                    f"field '{rule.field}', whose value cannot be read by the generated UI "
                    "code (BW resource reference or key/value table)")
        for child in f.fields:
            check(child, f"{path}.{child.name}", top=False)

    for f in resource.fields:
        check(f, f.name)


def _parse_one_shared_resource(item: dict, base_dir: Path | None,
                               seen: set[str]) -> SharedResource:
    name = _require_identifier(item.get("name"), "shared resource name", lowercased=True)
    if name in seen:
        raise ValueError(f"duplicate shared resource name '{name}'")
    seen.add(name)
    display = alias_value(item, "displayName", "display_name")
    resource = SharedResource(
        name=name,
        display_name=str(display) if display is not None else name,
        fields=_parse_fields(item.get("fields"), owner=f"shared resource {name}"),
        custom_sections=_parse_custom_sections(item.get("customSections"), name),
        test_connection=_parse_test_connection(item.get("testConnection"), name),
        icon=_icon_or_none(item, base_dir, f"shared resource {name}.icon"),
        abstract=bool(item.get("abstract", False)),
        extends=(str(item.get("extends")) if item.get("extends") else None),
    )
    _validate_test_connection_fields(resource)
    _validate_custom_section_clashes(resource)
    _validate_shared_resource_rules(resource)
    return resource


def _parse_resolved_shared_resources(
        entries: list[dict], base_dir: Path | None = None) -> tuple[list[SharedResource], set[str]]:
    """Parse inheritance-resolved resources; abstract ones are validated, not kept."""
    seen: set[str] = set()
    parsed = [_parse_one_shared_resource(item, base_dir, seen) for item in entries]
    concrete = [resource for resource in parsed if not resource.abstract]
    abstract_names = {resource.name for resource in parsed if resource.abstract}
    return concrete, abstract_names


def _flattened_feature_name(fields: list[Field], path: str) -> str | None:
    """Resolve a declared field path to the flattened EMF attribute name.

    Nested ``object`` fields become scalar EMF attributes whose names are the
    path segments joined in camel case (``advanced.operations`` ->
    ``advancedOperations``), mirroring the shared-resource model generator.
    """
    segments = path.split(".")
    field = next((f for f in fields if f.name == segments[0]), None)
    if field is None:
        return None
    name = segments[0]
    for segment in segments[1:]:
        if field.type != "object":
            return None
        field = next((f for f in field.fields if f.name == segment), None)
        if field is None:
            return None
        name += segment[:1].upper() + segment[1:]
    return name


def _flattened_names(fields: list[Field], prefix: str = "") -> set[str]:
    names: set[str] = set()
    for f in fields:
        name = f"{prefix}{f.name}" if not prefix else f"{prefix}{f.name[:1].upper() + f.name[1:]}"
        if f.type == "object" and f.fields:
            names |= _flattened_names(f.fields, name)
        else:
            names.add(name)
    return names
