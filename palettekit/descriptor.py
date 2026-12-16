"""Descriptor model for palette.yaml (SDK mode)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from urllib.parse import urlparse

import yaml

from .icons import validate_icon_path
from .inheritance import entry_names, resolve_activities, resolve_shared_resources
from .schema_import import import_schema_fields

ACTIVITY_KINDS = {"starter", "sync", "async", "signalin"}
ACTIVITY_KIND_ALIASES = {"signal-in": "signalin", "signal_in": "signalin"}
EVENT_SOURCE_KINDS = frozenset({"starter", "signalin"})
SCHEMA_MODES = {"inline", "dynamic"}
PROPERTY_TABS = {"general", "advanced"}
# Custom tab names (compared case-insensitively) that would collide with the
# generated General/Advanced sections or the Input/Output Editor tabs.
RESERVED_CUSTOM_TAB_NAMES = frozenset({"general", "advanced", "input", "output"})
# A shared-resource section named 'General' would be ambiguous with the
# generated main section (<Resource>MainSection).
RESERVED_CUSTOM_SECTION_NAMES = frozenset({"general"})
PROPERTY_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "double", "float", "decimal",
}
PROPERTY_CONTROLS = {"text", "password", "combo", "checkbox", "radio", "spinner",
                     "file", "directory", "datetime", "table", "activityReference",
                     "button"}
# A button is not a model attribute: no EMF feature, type, default or binding.
# It renders a SWT button whose click calls a user-owned handler class; only
# the keys in _BUTTON_ALLOWED_KEYS may accompany ``control: button``.
BUTTON_PROPERTY_CONTROLS = {"button"}
_BUTTON_ALLOWED_KEYS = frozenset({
    "name", "label", "tooltip", "tab", "control",
    "visibleWhen", "visible_when", "showWhen", "show_when", "shownWhen",
    "enabledWhen", "enabled_when",
})
# String-valued picker/datetime controls. The datetime control cannot be a
# module property (its BW field exposes no databinding value property).
PICKER_PROPERTY_CONTROLS = {"file", "directory", "datetime"}
# Controls bound manually instead of through an attribute-binding wrapper:
# a table edits a list of typed rows and an activity reference binds with
# BW's activity target-to-model strategy, so neither can be a module
# property. The activity-reference control is canonical camelCase (its
# descriptor spelling); input is accepted case-insensitively.
TABLE_REF_PROPERTY_CONTROLS = {"table", "activityReference"}
# Controls whose declared name is also their rule kind (never controllers).
_VERBATIM_RULE_KIND_CONTROLS = (
    frozenset({"radio"}) | PICKER_PROPERTY_CONTROLS | TABLE_REF_PROPERTY_CONTROLS
    | BUTTON_PROPERTY_CONTROLS)
# Scalar types a table column (one attribute of a generated row) may hold.
TABLE_COLUMN_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "double", "float", "decimal",
}
_TABLE_COLUMN_KEYS = {"name", "label", "type", "width", "editor"}
SPINNER_PROPERTY_TYPES = {"int", "integer", "short"}
FIELD_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "decimal", "double", "float", "date", "datetime", "time", "anyuri",
    "object", "array", "file",
}

# Reserved words that cannot be Java identifiers. Descriptor names become Java
# classes, packages and EMF features, so these would only fail later in javac.
JAVA_RESERVED = frozenset("""
abstract assert boolean break byte case catch char class const continue default
do double else enum extends final finally float for goto if implements import
instanceof int interface long native new package private protected public
return short static strictfp super switch synchronized this throw throws
transient try void volatile while true false null _
""".split())  # noqa: SIM905  # readable multi-line word list

# OSGi-style version: major[.minor[.micro[.qualifier]]]
_VERSION = re.compile(r"^\d+(\.\d+(\.\d+(\.[A-Za-z0-9_\-]+)?)?)?$")

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SEGMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
# BW shared-resource type QName: {namespace}LocalName
_QNAME = re.compile(r"^\{(?P<namespace>[^{}\s]+)\}(?P<local>[^{}\s]+)$")
# Native BW resource file extension, e.g. sslClientResource or userIdResource.
_RESOURCE_FILE_EXTENSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
# SWT file-dialog filter pattern, e.g. "*.json" (or "*.*" for every file).
_FILE_EXTENSION = re.compile(r"^\*(\.[A-Za-z0-9]+)+$|^\*\.\*$")


@dataclass
class VisibilityRule:
    field: str
    equals: str | None = None
    not_equals: str | None = None
    in_values: list[str] = dataclass_field(default_factory=list)


@dataclass
class ValueSource:
    """Dynamic values for a combo property.

    Exactly one form is used: ``property`` (another activity property holding
    the values) or ``resource`` + ``field`` (a field of a shared resource the
    activity references). ``field`` is a dot-separated path so a nested
    configuration object can be addressed (``advanced.operations``).
    """
    property: str | None = None
    resource: str | None = None
    field: str | None = None


@dataclass
class TableColumn:
    """One column of a ``table`` property: an attribute of the generated row."""

    name: str
    label: str = ""
    type: str = "string"
    width: int = 0               # 0 = default column width
    editor: str = ""             # text | checkbox (auto from type when empty)


@dataclass
class Property:
    name: str
    label: str
    type: str = "string"
    default: str = ""
    tooltip: str = ""
    tab: str = "general"          # general | advanced
    module_property: bool = True  # allow BW module property substitution
    resource: str | None = None   # shared resource name for resourceRef properties
    resource_type: str | None = None  # external BW SR QName, e.g. {http://...}TypeName
    control: str | None = None    # text|password|combo|checkbox|radio|spinner|
                                  # file|directory|datetime|table|
                                  # activityReference|button (auto when None)
    file_extensions: list[str] = dataclass_field(default_factory=list)  # file dialog filters
    file_dialog_title: str = ""   # picker dialog title (file/directory controls)
    columns: list[TableColumn] = dataclass_field(default_factory=list)  # table rows
    activity_filter: list[str] = dataclass_field(default_factory=list)  # activityRef types
    enum: list[str] = dataclass_field(default_factory=list)  # options for combo/radio
    values_from: ValueSource | None = None  # dynamic combo values
    validation: dict | None = None          # min/max for integer controls
    visible_when: VisibilityRule | None = None
    enabled_when: VisibilityRule | None = None
    required_when: VisibilityRule | None = None


@dataclass
class Field:
    name: str
    type: str = "string"
    optional: bool = False
    fields: list[Field] = dataclass_field(default_factory=list)
    item_name: str | None = None
    item_type: str = "string"
    enum: list[str] = dataclass_field(default_factory=list)
    resource_file_extension: str = ""
    resource_viewer: str = "resource"   # resource | identity
    value_map: dict | None = None       # e.g. {field: scheme, values: {HTTP: 8080}}
    hidden: bool = False                # keep in the EMF model, hide from the UI
    placeholder: str = ""               # hint text for empty text controls
    module_property: bool = True
    default: str = ""
    label: str = ""
    tooltip: str = ""
    section: str = "General"      # SR UI section/group name
    control: str | None = None    # text|password|combo|checkbox|radio|spinner (auto when None)
    resource_type: str | None = None  # external BW SR QName for SR reference fields
    visible_when: VisibilityRule | None = None
    enabled_when: VisibilityRule | None = None
    required_when: VisibilityRule | None = None
    validation: dict | None = None
    read_only: bool = False            # control stays populated but cannot be edited
    priority: int = 0                 # higher priority renders first within a section
    columns: list[dict] = dataclass_field(default_factory=list)  # table column definitions for arrays
    group: dict | None = None         # collapsible group inside a section


@dataclass
class CustomTab:
    """An extra property tab whose UI the palette author hand-writes.

    ``name`` is a Java identifier (the section class is
    ``<Activity><name>Section``); ``label`` defaults to ``name``.
    """
    name: str
    label: str = ""

    def __post_init__(self) -> None:
        if not self.label:
            self.label = self.name


@dataclass
class CustomSection:
    """An extra shared-resource form section the author hand-writes.

    ``name`` is a Java identifier (the section class is
    ``<Resource><name>Section``); ``label`` defaults to ``name``.
    """
    name: str
    label: str = ""

    def __post_init__(self) -> None:
        if not self.label:
            self.label = self.name


@dataclass
class TestConnection:
    """Design-time "Test Connection" hook for a shared resource.

    ``label`` is the button text (and section header) in the generated
    test-connection section; it defaults to ``"Test Connection"``.
    """
    label: str = "Test Connection"


@dataclass
class Activity:
    name: str
    description: str = ""
    documentation: str = ""     # longer description used in generated docs
    kind: str = "sync"            # starter | signalin | sync | async
    schema: str = "inline"       # inline | dynamic
    resource: str | None = None   # optional shared resource name
    runtime_template: str | None = None  # optional custom runtime template
    custom_tabs: list[CustomTab] = dataclass_field(default_factory=list)
    properties: list[Property] = dataclass_field(default_factory=list)
    input: list[Field] = dataclass_field(default_factory=list)
    output: list[Field] = dataclass_field(default_factory=list)
    fault: list[Field] = dataclass_field(default_factory=list)
    icon: Path | None = None          # optional PNG, resolved against the descriptor file
    abstract: bool = False            # template only; never generated (filtered at load)
    extends: str | None = None        # direct inheritance parent, when resolved from one

    @property
    def is_event_source(self) -> bool:
        return self.kind in EVENT_SOURCE_KINDS

    @property
    def general_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "general"]

    @property
    def advanced_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "advanced"]

    def custom_properties(self, tab_name: str) -> list[Property]:
        """Model-only properties declared on the custom tab ``tab_name``."""
        return [p for p in self.properties if p.tab == tab_name]

    @property
    def property(self) -> Property:
        general = self.general_properties
        if general:
            return general[0]
        if self.properties:
            return self.properties[0]
        return Property(name="property", label="Property")


@dataclass
class SharedResource:
    name: str
    display_name: str
    fields: list[Field] = dataclass_field(default_factory=list)
    custom_sections: list[CustomSection] = dataclass_field(default_factory=list)
    test_connection: TestConnection | None = None  # design-time test hook
    icon: Path | None = None          # optional PNG, resolved against the descriptor file
    abstract: bool = False            # template only; never generated (filtered at load)
    extends: str | None = None        # direct inheritance parent, when resolved from one

    def custom_fields(self, section_name: str) -> list[Field]:
        """Model-only top-level fields declared in the custom section."""
        return [f for f in self.fields if f.section == section_name]


@dataclass
class DocumentationLink:
    label: str
    url: str


@dataclass
class PaletteDocumentation:
    overview: str = ""
    links: list[DocumentationLink] = dataclass_field(default_factory=list)


@dataclass
class Palette:
    name: str
    display_name: str
    package: str
    namespace: str
    version: str
    provider: str
    documentation: PaletteDocumentation = dataclass_field(default_factory=PaletteDocumentation)
    icon: Path | None = None          # optional PNG, resolved against the descriptor file


@dataclass
class Descriptor:
    palette: Palette
    activities: list[Activity]
    shared_resources: list[SharedResource] = dataclass_field(default_factory=list)
    source: Path | None = None
    demo_app_dir: Path | None = None
    activities_from_inheritance: int = 0
    shared_resources_from_inheritance: int = 0

    @property
    def activity(self) -> Activity:
        """Backward-compatible accessor for the single-activity generator."""
        if not self.activities:
            raise ValueError("descriptor has no activities")
        return self.activities[0]


def _require_identifier(value: object, label: str, *, lowercased: bool = False,
                        allow_reserved: bool = False) -> str:
    """Validate a descriptor name.

    ``lowercased`` marks names the generators lower-case into Java package or
    bundle segments (palette, activity and shared-resource names), so
    ``Default`` is rejected just like ``default``. ``allow_reserved`` is for
    names that only become XSD elements (activity input/output/fault fields):
    verified against BW 6.12 that ``default``/``package``/``class``/``int``/
    ``new`` compile there. Property and shared-resource field names become
    Java fields and getters, where reserved words break javac (and ``class``
    collides with ``Object.getClass()``).
    """
    if not isinstance(value, str) or not _IDENTIFIER.match(value):
        raise ValueError(f"{label} must be a valid identifier (letters/digits/underscore, no leading digit): {value!r}")
    if not allow_reserved and (value in JAVA_RESERVED
                               or (lowercased and value.lower() in JAVA_RESERVED)):
        raise ValueError(f"{label} {value!r} is a reserved Java word; choose another name")
    return value


def _require_segment(value: object, label: str) -> str:
    if not isinstance(value, str) or not _SEGMENT.match(value):
        raise ValueError(f"{label} must be a dot-separated identifier: {value!r}")
    for part in value.split("."):
        if part in JAVA_RESERVED:
            raise ValueError(f"{label} segment {part!r} is a reserved Java word: {value!r}")
    return value


def _icon_or_none(item: dict, base_dir: Path | None, label: str) -> Path | None:
    """The optional ``icon`` PNG of a palette/activity/shared-resource entry.

    The path is relative to the descriptor file (an absolute path is kept
    as-is); a present-but-invalid value fails loading via
    :func:`palettekit.icons.validate_icon_path`.
    """
    if "icon" not in item:
        return None
    return validate_icon_path(item.get("icon"), base_dir or Path("."), label)


def _require_qname(value: str, label: str) -> str:
    """Validate a BW shared-resource type QName: ``{namespace}LocalName``."""
    if not isinstance(value, str) or not _QNAME.match(value):
        raise ValueError(
            f"{label} must be a QName of the form '{{namespace}}LocalName' with a non-empty "
            f"namespace and local name: {value!r}")
    return value


def _validate_resource_reference(label: str, resource_type: str | None,
                                 extension: str | None,
                                 *, extension_supported: bool = True) -> None:
    """Validate a BW shared-resource reference and its picker file extension.

    ``resourceType`` is the QName of the referenced BW resource type. The
    extension is what the native picker filters on, so it has to be declared
    explicitly instead of guessed from the QName's local name.
    """
    extension = (extension or "").strip()
    if not resource_type:
        if extension_supported and extension:
            raise ValueError(
                f"{label}: resourceFileExtension {extension!r} is set without resourceType; "
                "it only applies to a BW shared-resource reference")
        return
    _require_qname(str(resource_type), f"{label} resourceType")
    if not extension_supported:
        return
    if not extension:
        raise ValueError(
            f"{label}: resourceType {resource_type!r} requires resourceFileExtension "
            "(the native file extension of the referenced BW shared resource, "
            "e.g. sslClientResource)")
    if not _RESOURCE_FILE_EXTENSION.match(extension):
        raise ValueError(
            f"{label}: resourceFileExtension {extension!r} is not a valid file extension "
            "(letters, digits, '_', '-', '.'; no path separators or whitespace)")


def alias_value(mapping: dict, canonical: str, *aliases: str, default=None):
    """Value of *canonical* or the first alias spelling that is set.

    Schema-advertised aliases behave exactly like their canonical key; the
    canonical spelling always wins when both are present. A key explicitly set
    to null counts as unset, matching the loader's ``or``-chained lookups.
    """
    for key in (canonical, *aliases):
        value = mapping.get(key)
        if value is not None:
            return value
    return default


def _parse_rule(raw, owner: str) -> VisibilityRule | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError(f"{owner}: rule must be a mapping")
    field = raw.get('field') or raw.get('name')
    if not isinstance(field, str) or not field:
        raise ValueError(f"{owner}: rule.field is required")
    in_values = raw.get('in') or raw.get('inValues') or raw.get('values') or []
    if isinstance(in_values, str):
        in_values = [in_values]
    return VisibilityRule(
        field=field,
        equals=str(raw['equals']) if 'equals' in raw and raw['equals'] is not None else None,
        not_equals=str(raw['notEquals']) if 'notEquals' in raw and raw['notEquals'] is not None else (str(raw['not_equals']) if 'not_equals' in raw and raw['not_equals'] is not None else None),
        in_values=[str(v) for v in in_values],
    )


def _parse_visible_when(item: dict, owner: str) -> VisibilityRule | None:
    raw = alias_value(item, 'visibleWhen', 'visible_when', 'showWhen', 'show_when', 'shownWhen')
    return _parse_rule(raw, owner)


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


def _parse_value_source(raw, owner: str) -> ValueSource | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        return ValueSource(property=_require_identifier(raw, f"{owner} valuesFrom"))
    if not isinstance(raw, dict):
        raise ValueError(f"{owner}: valuesFrom must be a property name or a mapping")
    prop = raw.get("property")
    resource = raw.get("resource")
    field_name = raw.get("field")
    if prop is not None and (resource is not None or field_name is not None):
        raise ValueError(f"{owner}: valuesFrom takes either 'property' or 'resource' + 'field', not both")
    if prop is not None:
        return ValueSource(property=_require_identifier(str(prop), f"{owner} valuesFrom property"))
    if resource is not None or field_name is not None:
        if resource is None or field_name is None:
            raise ValueError(f"{owner}: valuesFrom needs both 'resource' and 'field'")
        field_path = str(field_name)
        for segment in field_path.split("."):
            _require_identifier(segment, f"{owner} valuesFrom field")
        return ValueSource(resource=_require_identifier(str(resource), f"{owner} valuesFrom resource"),
                           field=field_path)
    raise ValueError(f"{owner}: valuesFrom needs 'property' or 'resource' + 'field'")


def _validate_property_tab(item: dict, name: str, custom_tabs=()) -> str:
    tab = item.get("tab", "general")
    custom_names = {t.name for t in custom_tabs}
    if tab not in PROPERTY_TABS and tab not in custom_names:
        allowed = ", ".join(sorted(PROPERTY_TABS))
        custom = f" or a declared custom tab ({', '.join(sorted(custom_names))})" if custom_names else ""
        raise ValueError(
            f"property {name}: tab {tab!r} must be one of [{allowed}]{custom}")
    return tab


def _validated_custom_entry(item, *, owner: str, key: str, noun: str,
                            seen: dict[str, str], reserved: frozenset,
                            reserved_text: str) -> tuple[str, str]:
    """Validate one ``{name, label}`` custom tab/section entry."""
    if not isinstance(item, dict):
        raise ValueError(
            f"{owner}: {key} entries must be mappings "
            f"with 'name' and optional 'label': {item!r}")
    unknown = sorted(set(item) - {"name", "label"})
    if unknown:
        raise ValueError(
            f"{owner}: {noun} unknown key(s) {unknown}; "
            "allowed keys are 'name' and 'label'")
    name = _require_identifier(item.get("name"), f"{owner} {noun} name")
    if name.lower() in reserved:
        raise ValueError(
            f"{owner}: {noun} name {name!r} is reserved; {reserved_text}")
    if name.lower() in seen:
        raise ValueError(
            f"{owner}: duplicate {noun} name '{name}' "
            f"(already declared as '{seen[name.lower()]}')")
    seen[name.lower()] = name
    label = item.get("label")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError(
            f"{owner}: {noun} {name}: label must be a non-empty string")
    return name, label or name


def _parse_custom_tab(item, activity_name: str, seen: dict[str, str]) -> CustomTab:
    name, label = _validated_custom_entry(
        item, owner=f"activity {activity_name}", key="customTabs",
        noun="custom tab", seen=seen, reserved=RESERVED_CUSTOM_TAB_NAMES,
        reserved_text="'General', 'Advanced', 'Input' and 'Output' are generated tabs")
    return CustomTab(name=name, label=label)


def _parse_custom_tabs(raw, activity_name: str) -> list[CustomTab]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"activity {activity_name}: customTabs must be a list of mappings")
    seen: dict[str, str] = {}
    return [_parse_custom_tab(item, activity_name, seen) for item in raw]


def _parse_custom_section(item, resource_name: str, seen: dict[str, str]) -> CustomSection:
    name, label = _validated_custom_entry(
        item, owner=f"shared resource {resource_name}", key="customSections",
        noun="custom section", seen=seen, reserved=RESERVED_CUSTOM_SECTION_NAMES,
        reserved_text="'General' is the generated main section")
    return CustomSection(name=name, label=label)


def _parse_custom_sections(raw, resource_name: str) -> list[CustomSection]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(
            f"shared resource {resource_name}: customSections must be a list of mappings")
    seen: dict[str, str] = {}
    return [_parse_custom_section(item, resource_name, seen) for item in raw]


def _test_connection_label(raw: dict, resource_name: str) -> str:
    unknown = sorted(set(raw) - {"label"})
    if unknown:
        raise ValueError(
            f"shared resource {resource_name}: testConnection unknown key(s) "
            f"{unknown}; allowed keys are 'label'")
    label = raw.get("label")
    if label is None:
        return TestConnection().label
    if not isinstance(label, str) or not label.strip():
        raise ValueError(
            f"shared resource {resource_name}: testConnection label must be a "
            "non-empty string (it is the button text)")
    return label


def _parse_test_connection(raw, resource_name: str) -> TestConnection | None:
    """Parse ``testConnection``: absent/``false``, ``true``, or ``{label}``."""
    if raw is None or raw is False:
        return None
    if raw is True:
        return TestConnection()
    if not isinstance(raw, dict):
        raise ValueError(
            f"shared resource {resource_name}: testConnection must be true, "
            f"false, or a mapping with an optional 'label': {raw!r}")
    return TestConnection(label=_test_connection_label(raw, resource_name))


def _validate_property_validation(name: str, validation: object) -> None:
    if validation is not None and not isinstance(validation, dict):
        raise ValueError(f"property {name}: validation must be a mapping")


def _normalize_property_type(name: str, ptype: str, enum: list) -> str:
    if ptype in ("resourceref", "resource", "sharedresource"):
        ptype = "string"
    if ptype not in PROPERTY_TYPES:
        raise ValueError(f"property {name}: unsupported type {ptype!r}")
    if enum and ptype not in ("string",):
        raise ValueError(f"property {name}: enum/options are supported only for string type")
    return ptype


def _validate_property_control(name: str, *, ptype: str, control: str | None,
                               enum: list) -> None:
    if control and control not in PROPERTY_CONTROLS:
        raise ValueError(f"property {name}: unsupported control {control!r}")
    if control == "spinner" and ptype not in SPINNER_PROPERTY_TYPES:
        raise ValueError(f"property {name}: control 'spinner' needs an integer type "
                         f"({', '.join(sorted(SPINNER_PROPERTY_TYPES))})")
    if control == "spinner" and enum:
        raise ValueError(f"property {name}: control 'spinner' cannot use enum")


def _validate_property_values_from(name: str, *, control: str | None, enum: list,
                                   values_from: ValueSource | None) -> None:
    if enum and values_from:
        raise ValueError(f"property {name}: use enum or valuesFrom, not both")
    if values_from and control not in (None, "combo"):
        raise ValueError(f"property {name}: valuesFrom is only supported for combo controls")


def _parse_file_extensions(name: str, raw: object) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(
            f"property {name}: fileExtensions must be a list of filter patterns "
            "such as [\"*.json\", \"*.xml\"]")
    extensions = []
    for entry in raw:
        if not isinstance(entry, str) or not _FILE_EXTENSION.match(entry):
            raise ValueError(
                f"property {name}: fileExtensions entry {entry!r} is not a valid "
                "filter pattern (expected e.g. \"*.json\" or \"*.*\")")
        extensions.append(entry)
    return extensions


def _column_width(name: str, raw: object) -> int:
    if raw is None:
        return 0
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        raise ValueError(
            f"property {name}: column width must be a positive integer, got {raw!r}")
    return raw


def _parse_table_column(name: str, entry: object, seen: set[str]) -> TableColumn:
    if not isinstance(entry, dict):
        raise ValueError(f"property {name}: each entry in 'columns' must be a "
                         f"mapping with at least a 'name': {entry!r}")
    unknown = sorted(set(entry) - _TABLE_COLUMN_KEYS)
    if unknown:
        raise ValueError(f"property {name}: column has unknown key(s) {unknown}; "
                         f"allowed keys are {sorted(_TABLE_COLUMN_KEYS)}")
    col = _require_identifier(entry.get("name"), f"property {name} column name")
    if col[:1].upper() + col[1:] in seen:
        raise ValueError(
            f"property {name}: duplicate column name '{col}' (column names must be "
            "unique, also ignoring the case of the first letter, because each "
            "column becomes a Java accessor on the generated row class)")
    seen.add(col[:1].upper() + col[1:])
    ctype = str(entry.get("type") or "string").lower()
    if ctype not in TABLE_COLUMN_TYPES:
        raise ValueError(
            f"property {name}: column '{col}' has unsupported type {ctype!r}; "
            f"supported types are {sorted(TABLE_COLUMN_TYPES)}")
    editor = str(entry.get("editor") or "").lower()
    if editor and editor not in ("text", "checkbox"):
        raise ValueError(
            f"property {name}: column '{col}' editor must be 'text' or "
            f"'checkbox', got {editor!r}")
    return TableColumn(
        name=col, label=str(entry.get("label") or ""), type=ctype,
        width=_column_width(name, entry.get("width")), editor=editor)


def _parse_table_columns(name: str, raw: object) -> list[TableColumn]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(
            f"property {name}: columns must be a list of column mappings "
            "(each with at least a 'name')")
    seen: set[str] = set()
    return [_parse_table_column(name, entry, seen) for entry in raw]


def _parse_activity_filter(name: str, raw: object) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(
            f"property {name}: activityFilter must be a list of activity "
            "type names (strings)")
    allowed = []
    for entry in raw:
        if not isinstance(entry, str) or not entry.strip():
            raise ValueError(
                f"property {name}: activityFilter entries must be non-empty "
                f"activity type names, got {entry!r}")
        allowed.append(entry.strip())
    return allowed


def _validate_table_ref_scalar(name: str, *, control: str, ptype: str, enum: list,
                               module_property: bool, resource_ref: object,
                               resource_type: object) -> None:
    if ptype != "string":
        raise ValueError(
            f"property {name}: control '{control}' needs type 'string', "
            f"got type '{ptype}'")
    if enum:
        raise ValueError(f"property {name}: control '{control}' cannot use enum")
    if module_property:
        raise ValueError(
            f"property {name}: control '{control}' cannot be a module "
            "property; set moduleProperty: false (the BW field is bound "
            "manually and exposes no attribute-binding primitive)")
    if resource_ref or resource_type:
        raise ValueError(
            f"property {name}: control '{control}' cannot be combined with a "
            "resource reference (resource/resourceType)")


def _validate_table_default_columns(name: str, *, control: str, columns: list,
                                    default: str) -> None:
    if control != "table":
        return
    if default:
        raise ValueError(
            f"property {name}: control 'table' cannot have a default; "
            "table rows start empty")
    if not columns:
        raise ValueError(
            f"property {name}: control 'table' requires a non-empty "
            "'columns' list (each column needs at least a 'name')")


def _validate_table_ref_keys(name: str, *, control: str | None, columns: list,
                             activity_filter: list) -> None:
    if control != "table" and columns:
        raise ValueError(
            f"property {name}: columns is only supported for control 'table'")
    if control != "activityReference" and activity_filter:
        raise ValueError(
            f"property {name}: activityFilter is only supported for control "
            "'activityReference'")


def _validate_table_ref_control(name: str, *, ptype: str, control: str | None,
                                enum: list, module_property: bool,
                                resource_ref: object, resource_type: object,
                                columns: list, activity_filter: list,
                                default: str) -> None:
    if control in TABLE_REF_PROPERTY_CONTROLS:
        _validate_table_ref_scalar(
            name, control=control, ptype=ptype, enum=enum,
            module_property=module_property, resource_ref=resource_ref,
            resource_type=resource_type)
        _validate_table_default_columns(
            name, control=control, columns=columns, default=default)
    _validate_table_ref_keys(
        name, control=control, columns=columns, activity_filter=activity_filter)


def _validate_button_label(name: str, item: dict) -> None:
    if "label" not in item:
        return
    label = item.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(
            f"property {name}: control 'button' label must be a non-empty "
            "string (it is the button text); omit it to default to the name")


def _validate_button_property(name: str, item: dict, *, control: str | None,
                              tab: str) -> None:
    """A ``button`` is a clickable control, not a model property.

    Only ``name``, ``label``, ``tooltip``, ``tab`` and ``visibleWhen`` /
    ``enabledWhen`` rules (as a target, never as the controller) may be
    declared; every other key (``type``, ``default``, ``moduleProperty``,
    ``enum``, ``valuesFrom``, resource references, ``validation``,
    ``requiredWhen`` and the other controls' keys) is rejected so a button
    cannot silently become a model attribute.
    """
    if control not in BUTTON_PROPERTY_CONTROLS:
        return
    unknown = sorted(set(item) - _BUTTON_ALLOWED_KEYS)
    if unknown:
        raise ValueError(
            f"property {name}: control 'button' does not accept key(s) "
            f"{unknown}; a button is not a model property (no type, default, "
            "moduleProperty, enum, valuesFrom or resource reference) and "
            f"allows only {sorted(_BUTTON_ALLOWED_KEYS)}")
    if tab not in PROPERTY_TABS:
        raise ValueError(
            f"property {name}: control 'button' on tab {tab!r} is not "
            "supported; a button needs a generated General/Advanced section, "
            "while custom-tab properties are model attributes only")
    _validate_button_label(name, item)


def _validate_picker_property(name: str, *, ptype: str, control: str | None,
                              enum: list, module_property: bool,
                              resource_ref: object, resource_type: object,
                              file_extensions: list,
                              file_dialog_title: str) -> None:
    if control in PICKER_PROPERTY_CONTROLS:
        _validate_picker_control(
            name, ptype=ptype, control=control, enum=enum,
            module_property=module_property,
            resource_ref=resource_ref, resource_type=resource_type)
    _validate_picker_keys(
        name, control=control, file_extensions=file_extensions,
        file_dialog_title=file_dialog_title)


def _validate_picker_control(name: str, *, ptype: str, control: str,
                             enum: list, module_property: bool,
                             resource_ref: object, resource_type: object) -> None:
    if ptype != "string":
        raise ValueError(
            f"property {name}: control '{control}' needs type 'string' "
            f"(the model value is text), got type '{ptype}'")
    if enum:
        raise ValueError(f"property {name}: control '{control}' cannot use enum")
    if control == "datetime" and module_property:
        raise ValueError(
            f"property {name}: control 'datetime' cannot be a module property; "
            "set moduleProperty: false (the BW calendar/time field exposes no "
            "databinding value property, so it is bound manually)")
    if resource_ref or resource_type:
        raise ValueError(
            f"property {name}: control '{control}' cannot be combined with a "
            "resource reference (resource/resourceType)")


def _validate_picker_keys(name: str, *, control: str | None,
                          file_extensions: list,
                          file_dialog_title: str) -> None:
    if file_extensions and control != "file":
        raise ValueError(
            f"property {name}: fileExtensions is only supported for control 'file'")
    if file_dialog_title and control not in ("file", "directory"):
        raise ValueError(
            f"property {name}: fileDialogTitle is only supported for control "
            "'file' or 'directory'")


def _validate_property_resource_reference(name: str, resource_type: object) -> None:
    _validate_resource_reference(f"property {name}",
                                 str(resource_type) if resource_type else None,
                                 "", extension_supported=False)


def _build_property(item: dict, *, name: str, ptype: str, control: str | None,
                    module_property: bool, resource_ref: object, resource_type: object,
                    enum: list, values_from: ValueSource | None, validation: object,
                    tab: str, file_extensions: list,
                    file_dialog_title: str, columns: list,
                    activity_filter: list) -> Property:
    return Property(
        name=name,
        label=str(item.get("label", name)),
        type=ptype,
        default=str(item.get("default", "")),
        tooltip=str(item.get("tooltip", "")),
        tab=tab,
        module_property=module_property,
        resource=str(resource_ref) if resource_ref else None,
        resource_type=str(resource_type) if resource_type else None,
        control=control,
        file_extensions=list(file_extensions),
        file_dialog_title=file_dialog_title,
        columns=list(columns),
        activity_filter=list(activity_filter),
        enum=[str(x) for x in enum],
        values_from=values_from,
        validation=dict(validation) if isinstance(validation, dict) else None,
        visible_when=_parse_visible_when(item, f"property {name}"),
        enabled_when=_parse_rule(
            item.get("enabledWhen") or item.get("enabled_when"), f"property {name} enabledWhen"),
        required_when=_parse_rule(
            item.get("requiredWhen") or item.get("required_when"), f"property {name} requiredWhen"),
    )


@dataclass
class _PropertyItemInputs:
    ptype: str
    control: str | None
    module_property: bool
    resource_ref: object
    resource_type: object
    enum: list
    file_extensions: list = dataclass_field(default_factory=list)
    file_dialog_title: str = ""
    columns: list = dataclass_field(default_factory=list)
    activity_filter: list = dataclass_field(default_factory=list)


def _canonical_control(raw: object) -> str | None:
    """Lower-case a control name, keeping ``activityReference`` camelCase."""
    control = str(raw or "").strip().lower()
    if control == "activityreference":
        return "activityReference"
    return control or None


def _property_item_inputs(item: dict) -> _PropertyItemInputs:
    ptype = str(item.get("type", "string")).lower()
    control = _canonical_control(item.get("control"))
    # A plain radio has no module-property primitive; only opt in explicitly.
    # The datetime, table and activity-reference controls likewise default to
    # no module property (and reject an explicit true during validation). A
    # button has no model value at all, so it never is a module property.
    module_default = control not in (
        "radio", "datetime", *TABLE_REF_PROPERTY_CONTROLS, *BUTTON_PROPERTY_CONTROLS)
    module_property = bool(item.get("moduleProperty", item.get("module_property", module_default)))
    resource_ref = item.get("resource") or item.get("resourceRef")
    resource_type = item.get("resourceType") or item.get("resource_type") or item.get("qname")
    enum = list(item.get("enum") or item.get("options") or [])
    prop_name = str(item.get("name", "property"))
    return _PropertyItemInputs(
        ptype=ptype, control=control, module_property=module_property,
        resource_ref=resource_ref, resource_type=resource_type, enum=enum,
        file_extensions=_parse_file_extensions(prop_name, item.get("fileExtensions")),
        file_dialog_title=str(item.get("fileDialogTitle") or ""),
        columns=_parse_table_columns(prop_name, item.get("columns")),
        activity_filter=_parse_activity_filter(prop_name, item.get("activityFilter")))


def _parse_properties(raw: dict | list | None, custom_tabs=()) -> list[Property]:
    if not raw:
        return []
    items = [raw] if isinstance(raw, dict) else list(raw)
    out = []
    seen: set[str] = set()
    for item in items:
        name = _require_identifier(item.get("name", "property"), "property name")
        if name in seen:
            raise ValueError(f"duplicate property name '{name}'")
        seen.add(name)
        tab = _validate_property_tab(item, name, custom_tabs)
        inputs = _property_item_inputs(item)
        values_from = _parse_value_source(item.get("valuesFrom"), f"property {name}")
        validation = item.get("validation")
        _validate_property_validation(name, validation)
        _validate_button_property(name, item, control=inputs.control, tab=tab)
        ptype = _normalize_property_type(name, inputs.ptype, inputs.enum)
        _validate_property_control(name, ptype=ptype, control=inputs.control, enum=inputs.enum)
        _validate_property_values_from(
            name, control=inputs.control, enum=inputs.enum, values_from=values_from)
        _validate_picker_property(
            name, ptype=ptype, control=inputs.control, enum=inputs.enum,
            module_property=inputs.module_property,
            resource_ref=inputs.resource_ref, resource_type=inputs.resource_type,
            file_extensions=inputs.file_extensions,
            file_dialog_title=inputs.file_dialog_title)
        _validate_table_ref_control(
            name, ptype=ptype, control=inputs.control, enum=inputs.enum,
            module_property=inputs.module_property,
            resource_ref=inputs.resource_ref, resource_type=inputs.resource_type,
            columns=inputs.columns, activity_filter=inputs.activity_filter,
            default=str(item.get("default", "")))
        _validate_property_resource_reference(name, inputs.resource_type)
        out.append(_build_property(
            item, name=name, ptype=ptype, control=inputs.control,
            module_property=inputs.module_property, resource_ref=inputs.resource_ref,
            resource_type=inputs.resource_type, enum=inputs.enum,
            values_from=values_from, validation=validation, tab=tab,
            file_extensions=inputs.file_extensions,
            file_dialog_title=inputs.file_dialog_title,
            columns=inputs.columns, activity_filter=inputs.activity_filter))
    return out


def _property_rule_kind(prop: Property) -> str:
    """Native control a property renders with, mirroring the section generator."""
    control = _canonical_control(prop.control) or ""
    if prop.type in ("boolean", "bool") or control == "checkbox":
        return "checkbox"
    if control in _VERBATIM_RULE_KIND_CONTROLS:
        return control
    if control == "spinner" or (prop.type in SPINNER_PROPERTY_TYPES and not control):
        return "spinner"
    if control == "combo" or prop.enum or prop.values_from:
        return "combo"
    if control == "password" or prop.type == "password":
        return "password"
    return "text"


def implicit_resource_picker(activity: Activity) -> Property | None:
    """The property the activity-level ``resource:`` shorthand turns into a picker.

    The shorthand only applies to the first General-tab property (or the first
    property when there is no General tab) when that property is a plain field:
    no ``default``, no ``control``/``enum``/``valuesFrom`` and no declared type
    other than ``string``. Anything else is an ordinary property and must never
    silently become a shared-resource picker.
    """
    if not activity.resource:
        return None
    general = activity.general_properties
    first = general[0] if general else (activity.properties[0] if activity.properties else None)
    if first is None:
        return None
    if first.default or first.control or first.enum or first.values_from:
        return None
    if first.type not in ("", "string"):
        return None
    return first


def is_resource_ref_property(activity: Activity, prop: Property) -> bool:
    """Whether the generator renders *prop* as a shared-resource reference.

    An explicit property-level ``resource``/``resourceType`` always wins; the
    activity-level ``resource:`` shorthand only applies through
    :func:`implicit_resource_picker`.
    """
    if prop.resource or prop.resource_type:
        return True
    picker = implicit_resource_picker(activity)
    return picker is not None and picker.name == prop.name


def _picker_property_name(resource_name: str) -> str:
    """Lower-camel name suggested for a picker (``ApiConnection`` -> ``apiConnection``)."""
    match = re.match(r"^([A-Z]+)([A-Z][a-z].*)$", resource_name)
    if match:
        return match.group(1).lower() + match.group(2)
    return resource_name[:1].lower() + resource_name[1:]


def resource_picker_warnings(descriptor: Descriptor) -> list[str]:
    """Warn about activities that bind a shared resource but expose no picker.

    The binding is only selectable in Studio through a picker property (an
    explicit property-level ``resource``/``resourceType`` or the implicit
    shorthand); without one the declared ``resource:`` is dead weight. This is
    a warning, not an error, so existing descriptors keep loading.
    """
    warnings: list[str] = []
    for activity in descriptor.activities:
        if not activity.resource:
            continue
        if any(is_resource_ref_property(activity, prop) for prop in activity.properties):
            continue
        suggestion = _picker_property_name(activity.resource)
        warnings.append(
            f"activity {activity.name} binds shared resource {activity.resource} "
            f"but has no picker property; add {{ name: {suggestion}, "
            f"resource: {activity.resource} }} so the resource can be chosen in Studio")
    return warnings


_PROPERTY_RULE_ATTRS = (("visibleWhen", "visible_when"),
                       ("enabledWhen", "enabled_when"),
                       ("requiredWhen", "required_when"))


def _resolve_property_rule_target(prop: Property, prefix: str,
                                  rule: VisibilityRule, by_name: dict[str, Property],
                                  by_tab: dict[str, dict[str, Property]]) -> Property:
    if rule.field == prop.name:
        raise ValueError(
            f"{prefix} references itself ('{rule.field}'); a conditional rule "
            "must reference another property in the same tab")
    target = by_tab[prop.tab].get(rule.field)
    if target is None:
        other = by_name.get(rule.field)
        if other is not None:
            raise ValueError(
                f"{prefix} references property '{rule.field}' in tab '{other.tab}', "
                f"but '{prop.name}' is in tab '{prop.tab}'; conditional rules can "
                "only reference a property in the same tab")
        raise ValueError(
            f"{prefix} references unknown property '{rule.field}'; the rule must "
            f"name another property in tab '{prop.tab}' of this activity")
    return target


def _is_supported_rule_controller(kind: str, target: Property) -> bool:
    return (
        kind == "checkbox"
        or (kind == "combo" and target.type == "string")
        or (kind == "text" and target.type == "string")
    )


def _validate_rule_controller(activity: Activity, target: Property, prefix: str,
                              rule: VisibilityRule) -> str:
    if is_resource_ref_property(activity, target):
        raise ValueError(
            f"{prefix} references property '{rule.field}', which is a shared-resource "
            "reference whose value cannot be read by the generated UI code; supported "
            "controllers are boolean/checkbox, string with a text control and "
            "combo/enum string properties")
    kind = _property_rule_kind(target)
    if not _is_supported_rule_controller(kind, target):
        raise ValueError(
            f"{prefix} references property '{rule.field}', whose control '{kind}' "
            "cannot drive a conditional rule; supported controllers are "
            "boolean/checkbox, string with a text control and combo/enum string "
            "properties (password, spinner, radio, file, directory, datetime, "
            "table, activityReference, button and resource references are not supported)")
    return kind


def _validate_checkbox_rule_values(kind: str, prefix: str, rule: VisibilityRule) -> None:
    if kind != "checkbox":
        return
    checks = [(rule.equals, "equals"), (rule.not_equals, "notEquals")]
    checks += [(value, "in") for value in rule.in_values]
    for value, key in checks:
        if value is not None and str(value).lower() not in ("true", "false"):
            raise ValueError(
                f"{prefix} references boolean property '{rule.field}' but "
                f"{key} must be \"true\" or \"false\", got {value!r}")


def _validate_property_rule(activity: Activity, prop: Property, label: str,
                            rule: VisibilityRule, by_name: dict[str, Property],
                            by_tab: dict[str, dict[str, Property]]) -> None:
    prefix = f"activity {activity.name}: property '{prop.name}' {label}"
    target = _resolve_property_rule_target(prop, prefix, rule, by_name, by_tab)
    kind = _validate_rule_controller(activity, target, prefix, rule)
    _validate_checkbox_rule_values(kind, prefix, rule)


def _validate_property_rules(activity: Activity) -> None:
    """Reject activity-property rules the section generator would ignore.

    A rule may only drive (and be driven by) a property in the same tab --
    general and advanced are separate generated section classes -- and the
    controlling property must be readable by the generated UI code: a
    boolean/checkbox, a string text control or a combo/enum string.
    """
    by_name = {p.name: p for p in activity.properties}
    tabs = PROPERTY_TABS | {p.tab for p in activity.properties}
    by_tab: dict[str, dict[str, Property]] = {
        tab: {p.name: p for p in activity.properties if p.tab == tab}
        for tab in tabs
    }
    for prop in activity.properties:
        for label, attr in _PROPERTY_RULE_ATTRS:
            rule = getattr(prop, attr, None)
            if not rule:
                continue
            if prop.tab not in PROPERTY_TABS:
                raise ValueError(
                    f"activity {activity.name}: property '{prop.name}' {label} is on "
                    f"custom tab '{prop.tab}'; conditional rules are not generated for "
                    "custom tabs (implement them in your hand-written section class)")
            _validate_property_rule(activity, prop, label, rule, by_name, by_tab)


# Built-in runtime variants. Anything else must be a template directory.
RUNTIME_VARIANTS = ("sync", "async", "starter", "signalin")
_VARIANT_DIR = Path(__file__).resolve().parent / "templates" / "variants"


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


def _parse_documentation_link(item: object, owner: str) -> DocumentationLink:
    if not isinstance(item, dict):
        raise ValueError(f"{owner}: each link must be a mapping with 'label' and 'url'")
    unknown = sorted(set(item) - {"label", "url"})
    if unknown:
        raise ValueError(f"{owner}: unknown link key(s) {unknown}; allowed keys are 'label' and 'url'")
    label = item.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{owner}: link label must be a non-empty string")
    url = item.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValueError(f"{owner}: link url must be a non-empty string")
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(
            f"{owner}: link url must be an http or https URL with a host: {url!r}")
    return DocumentationLink(label=label, url=url.strip())


def _parse_documentation(raw: object, owner: str) -> PaletteDocumentation:
    if raw is None:
        return PaletteDocumentation()
    if not isinstance(raw, dict):
        raise ValueError(f"{owner} must be a mapping with 'overview' and 'links'")
    unknown = sorted(set(raw) - {"overview", "links"})
    if unknown:
        raise ValueError(f"{owner}: unknown key(s) {unknown}; allowed keys are 'overview' and 'links'")
    overview = raw.get("overview", "")
    if overview is None:
        overview = ""
    if not isinstance(overview, str):
        raise ValueError(f"{owner}.overview must be a string")
    links_raw = raw.get("links", [])
    if links_raw is None:
        links_raw = []
    if not isinstance(links_raw, list):
        raise ValueError(f"{owner}.links must be a list of links")
    return PaletteDocumentation(
        overview=overview,
        links=[_parse_documentation_link(item, f"{owner}.links") for item in links_raw],
    )


def _merge_documentation(top: PaletteDocumentation, nested: PaletteDocumentation) -> PaletteDocumentation:
    links = list(top.links)
    seen = {(link.label, link.url) for link in links}
    for link in nested.links:
        if (link.label, link.url) not in seen:
            links.append(link)
            seen.add((link.label, link.url))
    return PaletteDocumentation(overview=nested.overview or top.overview, links=links)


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


def _load_yaml_file(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as e:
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


SUPPORTED_SCHEMA_VERSIONS = {1, "1", "1.0"}


def _read_descriptor_data(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as e:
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
