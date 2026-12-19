"""Load a palette descriptor file and validate cross-entry references."""

from __future__ import annotations

from pathlib import Path

import yaml

from ..inheritance import entry_names, resolve_activities, resolve_shared_resources
from .activities import _parse_activity
from .constants import _VERSION
from .documentation import _merge_documentation, _parse_documentation
from .model import (
    Activity,
    Descriptor,
    Palette,
    PaletteDocumentation,
    Property,
    SharedResource,
    ValueSource,
)
from .shared_resources import (
    _flattened_feature_name,
    _flattened_names,
    _parse_resolved_shared_resources,
)
from .validation import _icon_or_none, _require_identifier, _require_segment, alias_value


def _load_yaml_file(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as e:
        # Wrap any YAML parse failure in a ValueError with the file path (keep the from e chain).
        raise ValueError(f"{path}: failed to parse YAML: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"{path}: YAML root must be a mapping")
    return data


def _resolve_ref(item: dict, base_dir: Path, label: str) -> dict:
    ref = item.get("ref")
    if not ref:
        return item
    ref_path = (base_dir / str(ref)).resolve()
    if not ref_path.exists():
        raise ValueError(f"{label} ref not found: {ref} ({ref_path})")
    data = _load_yaml_file(ref_path)
    # allow wrapped form
    if label == "activity" and isinstance(data.get("activity"), dict):
        data = data["activity"]
    if label == "sharedResource" and isinstance(data.get("sharedResource"), dict):
        data = data["sharedResource"]
    merged = dict(data)
    merged.pop("ref", None)
    return merged


def _resolve_items(raw: list | None, base_dir: Path, label: str) -> list[dict]:
    out = []
    for item in raw or []:
        if not isinstance(item, dict):
            raise ValueError(f"{label} entry must be a mapping: {item!r}")
        out.append(_resolve_ref(item, base_dir, label))
    return out


SUPPORTED_SCHEMA_VERSIONS = {1, "1", "1.0"}


def _read_descriptor_data(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as e:
        # Wrap any YAML parse failure in a ValueError with the file path (keep the from e chain).
        raise ValueError(f"{path}: failed to parse YAML: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"{path}: descriptor root must be a mapping")
    return data


def _validate_schema_version(path: Path, data: dict) -> None:
    schema_version = data.get("schemaVersion", 1)
    if schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ValueError(f"{path}: unsupported schemaVersion '{schema_version}' (supported: 1)")


def _parse_resolved_activities(path: Path, entries: list[dict]) -> list[Activity]:
    """Parse inheritance-resolved activities; abstract ones are validated, not kept."""
    activities = [_parse_activity(a, path.parent) for a in entries]
    if not activities:
        raise ValueError(f"{path}: descriptor must declare at least one activity")
    names = [a.name for a in activities]
    if len(names) != len(set(names)):
        raise ValueError(f"activity names must be unique: {names}")
    concrete = [activity for activity in activities if not activity.abstract]
    if not concrete:
        raise ValueError(
            f"{path}: descriptor must declare at least one non-abstract activity "
            f"(all {len(activities)} activities are abstract)")
    return concrete


def _validate_activity_resource(path: Path, activity: Activity, shared_names: set[str],
                                abstract_shared_names: set[str] | None = None) -> None:
    if activity.resource and activity.resource in (abstract_shared_names or set()):
        raise ValueError(
            f"{path}: activity {activity.name}: resource '{activity.resource}' "
            "is abstract and is not generated; extend it with a concrete shared resource"
        )
    if activity.resource and activity.resource not in shared_names:
        raise ValueError(
            f"{path}: activity {activity.name}: resource '{activity.resource}' "
            "is not declared under sharedResources"
        )


def _resolve_values_from_resource(path: Path, activity: Activity, prop: Property,
                                  source: ValueSource, shared_names: set[str],
                                  shared_by_name: dict[str, SharedResource],
                                  abstract_shared_names: set[str] | None = None) -> None:
    if source.resource in (abstract_shared_names or set()):
        raise ValueError(
            f"{path}: activity {activity.name}.property '{prop.name}': valuesFrom resource "
            f"'{source.resource}' is abstract and is not generated; "
            "extend it with a concrete shared resource")
    if source.resource not in shared_names:
        raise ValueError(
            f"{path}: activity {activity.name}.property '{prop.name}': valuesFrom resource "
            f"'{source.resource}' is not declared under sharedResources")
    resource = shared_by_name[str(source.resource)]
    feature = _flattened_feature_name(resource.fields, source.field or "")
    if feature is None and source.field in _flattened_names(resource.fields):
        feature = source.field
    if feature is None:
        raise ValueError(
            f"{path}: activity {activity.name}.property '{prop.name}': valuesFrom field "
            f"'{source.field}' is not declared on shared resource '{source.resource}' "
            "(nested paths may only descend through object fields)")
    # Store the EMF attribute the design section reads.
    source.field = feature


def _validate_property_shared_resource(path: Path, activity: Activity, prop: Property,
                                       shared_names: set[str],
                                       shared_by_name: dict[str, SharedResource],
                                       abstract_shared_names: set[str] | None = None) -> None:
    if prop.resource and prop.resource in (abstract_shared_names or set()):
        raise ValueError(
            f"{path}: activity {activity.name}.property '{prop.name}': resource "
            f"'{prop.resource}' is abstract and is not generated; "
            "extend it with a concrete shared resource")
    if prop.resource and prop.resource not in shared_names:
        raise ValueError(
            f"{path}: activity {activity.name}.property '{prop.name}': resource '{prop.resource}' "
            "is not declared under sharedResources"
        )
    source = prop.values_from
    if source and source.resource:
        _resolve_values_from_resource(
            path, activity, prop, source, shared_names, shared_by_name,
            abstract_shared_names)


def _validate_activities_against_shared_resources(
        path: Path, activities: list[Activity], shared: list[SharedResource],
        abstract_shared_names: set[str] | None = None) -> None:
    shared_names = {r.name for r in shared}
    shared_by_name = {r.name: r for r in shared}
    for activity in activities:
        _validate_activity_resource(path, activity, shared_names, abstract_shared_names)
        # validate per-property resource refs
        for prop in activity.properties:
            _validate_property_shared_resource(
                path, activity, prop, shared_names, shared_by_name, abstract_shared_names)


def _parse_palette(data: dict, documentation: PaletteDocumentation | None = None,
                   base_dir: Path | None = None) -> Palette:
    p = data.get("palette") or {}
    name = _require_identifier(p.get("name"), "palette.name", lowercased=True)
    package = _require_segment(p.get("package"), "palette.package")
    namespace = str(p.get("namespace", f"http://ns.example.com/bw/palette/{name.lower()}"))
    if not namespace.strip():
        raise ValueError("palette.namespace must not be empty")
    version = str(p.get("version", "1.0.0")).strip()
    if not version:
        raise ValueError("palette.version must not be empty")
    if not _VERSION.match(version):
        raise ValueError(
            f"palette.version {version!r} is not a valid version "
            "(expected major.minor.micro, e.g. 1.0.0)")
    display = alias_value(p, "displayName", "display_name")
    return Palette(
        name=name,
        display_name=str(display) if display is not None else name,
        package=package,
        namespace=namespace,
        version=version,
        provider=str(p.get("provider", "Example Corp")),
        documentation=documentation or PaletteDocumentation(),
        icon=_icon_or_none(p if isinstance(p, dict) else {}, base_dir, "palette.icon"),
    )


def _demo_app_dir(path: Path, data: dict) -> Path | None:
    demo = data.get("demo") or {}
    app_dir = alias_value(demo, "appDir", "app_dir")
    if app_dir:
        return (path.parent / app_dir).resolve()
    return None


def load(path: str | Path) -> Descriptor:
    path = Path(path)
    data = _read_descriptor_data(path)
    _validate_schema_version(path, data)
    activity_items = _resolve_items(data.get("activities") or [], path.parent, "activity")
    if not activity_items:
        raise ValueError(f"{path}: descriptor must declare at least one activity")
    shared_items = _resolve_items(
        data.get("sharedResources") or data.get("shared_resources"),
        path.parent, "sharedResource")
    # Inheritance is resolved on the raw mappings before any other
    # validation; abstract entries are parsed (validated) below but kept
    # out of the Descriptor, so generators only ever see concrete entries.
    resolved_activities = resolve_activities(activity_items, entry_names(shared_items))
    activities = _parse_resolved_activities(path, resolved_activities.entries)
    # Multiple shared resources are supported (e.g. client + server/listener).
    # Each SR generates its own model/design/runtime feature set.
    resolved_shared = resolve_shared_resources(shared_items, entry_names(activity_items))
    shared, abstract_shared_names = _parse_resolved_shared_resources(
        resolved_shared.entries, base_dir=path.parent)
    _validate_activities_against_shared_resources(
        path, activities, shared, abstract_shared_names)
    palette_raw = data.get("palette") or {}
    nested_doc = _parse_documentation(
        palette_raw.get("documentation") if isinstance(palette_raw, dict) else None,
        "palette.documentation")
    top_doc = _parse_documentation(data.get("documentation"), "documentation")
    palette = _parse_palette(data, _merge_documentation(top_doc, nested_doc),
                             base_dir=path.parent)
    return Descriptor(
        palette=palette,
        activities=activities,
        shared_resources=shared,
        source=path,
        demo_app_dir=_demo_app_dir(path, data),
        activities_from_inheritance=sum(1 for a in activities if a.extends),
        shared_resources_from_inheritance=sum(1 for s in shared if s.extends),
    )
