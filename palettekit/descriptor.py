"""Descriptor model for palette.yaml (SDK mode)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path

import yaml

ACTIVITY_KINDS = {"starter", "sync", "async"}
SCHEMA_MODES = {"inline", "dynamic"}
PROPERTY_TABS = {"general", "advanced"}
PROPERTY_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "double", "float", "decimal",
}
PROPERTY_CONTROLS = {"text", "password", "combo", "checkbox", "radio", "spinner"}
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
    control: str | None = None    # text|password|combo|checkbox|radio|spinner (auto when None)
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
class Activity:
    name: str
    description: str = ""
    kind: str = "sync"            # starter | sync | async
    schema: str = "inline"       # inline | dynamic
    resource: str | None = None   # optional shared resource name
    runtime_template: str | None = None  # optional custom runtime template
    properties: list[Property] = dataclass_field(default_factory=list)
    input: list[Field] = dataclass_field(default_factory=list)
    output: list[Field] = dataclass_field(default_factory=list)
    fault: list[Field] = dataclass_field(default_factory=list)

    @property
    def general_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "general"]

    @property
    def advanced_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "advanced"]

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


@dataclass
class Palette:
    name: str
    display_name: str
    package: str
    namespace: str
    version: str
    provider: str


@dataclass
class Descriptor:
    palette: Palette
    activities: list[Activity]
    shared_resources: list[SharedResource] = dataclass_field(default_factory=list)
    source: Path | None = None
    demo_app_dir: Path | None = None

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
    raw = item.get('visibleWhen') or item.get('visible_when') or item.get('showWhen') or item.get('show_when')
    return _parse_rule(raw, owner)


def _parse_fields(raw: list | None, *, xsd_only: bool = False, owner: str = "") -> list[Field]:
    out: list[Field] = []
    seen: set[str] = set()
    for item in raw or []:
        name = _require_identifier(item.get("name"), "field name", allow_reserved=xsd_only)
        label = f"{owner}: field {name}" if owner else f"field {name}"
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
        ftype = item.get("type", "string")
        if ftype not in FIELD_TYPES:
            raise ValueError(f"field {name}: unsupported type '{ftype}'")
        if item.get("enum") and ftype != "string":
            raise ValueError(f"field {name}: enum is only supported for string fields")
        item_name = item.get("itemName")
        if item_name is not None:
            item_name = _require_identifier(item_name, f"field {name} itemName",
                                            allow_reserved=xsd_only)
        item_type = item.get("itemType", "string")
        if (item_type not in FIELD_TYPES or item_type in {"object", "array"}) \
                and item.get("itemType") is not None:
            raise ValueError(f"field {name}: unsupported itemType '{item_type}'")
        nested = _parse_fields(item.get("fields"), xsd_only=xsd_only, owner=owner)
        if ftype == "object" and not nested:
            pass  # allow empty object; generator/schema will emit empty sequence
        if ftype == "array" and nested and item.get("itemType"):
            raise ValueError(f"field {name}: array with nested fields cannot also set itemType")
        resource_type = (str(item.get("resourceType") or item.get("resource_type") or item.get("qname"))
                         if (item.get("resourceType") or item.get("resource_type") or item.get("qname")) else None)
        resource_extension = str(item.get("resourceFileExtension") or "").strip()
        _validate_resource_reference(label, resource_type, resource_extension)
        out.append(
            Field(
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
                value_map=(dict(item.get("valueMap")) if isinstance(item.get("valueMap"), dict) else None),
                hidden=bool(item.get("hidden", False)),
                placeholder=str(item.get("placeholder", "")),
                visible_when=_parse_visible_when(item, label),
                enabled_when=_parse_rule(item.get("enabledWhen") or item.get("enabled_when"), f"{label} enabledWhen"),
                required_when=_parse_rule(item.get("requiredWhen") or item.get("required_when"), f"{label} requiredWhen"),
                validation=(dict(item.get("validation")) if isinstance(item.get("validation"), dict) else None),
                read_only=bool(item.get("readOnly", False)),
                priority=(int(item.get("priority", 0) or 0)),
                columns=[dict(c) for c in (item.get("columns") or []) if isinstance(c, dict)],
                group=((dict(item["group"]) if isinstance(item.get("group"), dict) else {"name": str(item["group"])}) if item.get("group") else None),
            )
        )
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


def _parse_properties(raw: dict | list | None) -> list[Property]:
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
        tab = item.get("tab", "general")
        if tab not in PROPERTY_TABS:
            raise ValueError(f"property {name}: tab must be one of {sorted(PROPERTY_TABS)}")
        ptype = str(item.get("type", "string")).lower()
        control = str(item.get("control", "")).lower().strip() or None
        # A plain radio has no module-property primitive; only opt in explicitly.
        module_default = control != "radio"
        module_property = bool(item.get("moduleProperty", item.get("module_property", module_default)))
        resource_ref = item.get("resource") or item.get("resourceRef")
        resource_type = item.get("resourceType") or item.get("resource_type") or item.get("qname")
        enum = list(item.get("enum") or item.get("options") or [])
        values_from = _parse_value_source(item.get("valuesFrom"), f"property {name}")
        validation = item.get("validation")
        if validation is not None and not isinstance(validation, dict):
            raise ValueError(f"property {name}: validation must be a mapping")
        if ptype in ("resourceref", "resource", "sharedresource"):
            ptype = "string"
        if ptype not in PROPERTY_TYPES:
            raise ValueError(f"property {name}: unsupported type {ptype!r}")
        if enum and ptype not in ("string",):
            raise ValueError(f"property {name}: enum/options are supported only for string type")
        if control and control not in PROPERTY_CONTROLS:
            raise ValueError(f"property {name}: unsupported control {control!r}")
        if control == "spinner" and ptype not in SPINNER_PROPERTY_TYPES:
            raise ValueError(f"property {name}: control 'spinner' needs an integer type "
                             f"({', '.join(sorted(SPINNER_PROPERTY_TYPES))})")
        if control == "spinner" and enum:
            raise ValueError(f"property {name}: control 'spinner' cannot use enum")
        if enum and values_from:
            raise ValueError(f"property {name}: use enum or valuesFrom, not both")
        if values_from and control not in (None, "combo"):
            raise ValueError(f"property {name}: valuesFrom is only supported for combo controls")
        _validate_resource_reference(f"property {name}", str(resource_type) if resource_type else None,
                                     "", extension_supported=False)
        out.append(
            Property(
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
                enum=[str(x) for x in enum],
                values_from=values_from,
                validation=dict(validation) if isinstance(validation, dict) else None,
                visible_when=_parse_visible_when(item, f"property {name}"),
                enabled_when=_parse_rule(item.get("enabledWhen") or item.get("enabled_when"), f"property {name} enabledWhen"),
                required_when=_parse_rule(item.get("requiredWhen") or item.get("required_when"), f"property {name} requiredWhen"),
            )
        )
    return out


def _property_rule_kind(prop: Property) -> str:
    """Native control a property renders with, mirroring the section generator."""
    control = (prop.control or "").lower()
    if prop.type in ("boolean", "bool") or control == "checkbox":
        return "checkbox"
    if control == "radio":
        return "radio"
    if control == "spinner" or (prop.type in SPINNER_PROPERTY_TYPES and not control):
        return "spinner"
    if control == "combo" or prop.enum or prop.values_from:
        return "combo"
    if control == "password" or prop.type == "password":
        return "password"
    return "text"


def _is_resource_ref_property(activity: Activity, prop: Property) -> bool:
    """Whether the generator renders *prop* as a shared-resource reference."""
    if prop.resource or prop.resource_type:
        return True
    if not activity.resource or prop.control or prop.enum or prop.values_from:
        return False
    general = activity.general_properties
    first = general[0] if general else (activity.properties[0] if activity.properties else None)
    return first is not None and first.name == prop.name


def _validate_property_rules(activity: Activity) -> None:
    """Reject activity-property rules the section generator would ignore.

    A rule may only drive (and be driven by) a property in the same tab --
    general and advanced are separate generated section classes -- and the
    controlling property must be readable by the generated UI code: a
    boolean/checkbox, a string text control or a combo/enum string.
    """
    by_name = {p.name: p for p in activity.properties}
    by_tab: dict[str, dict[str, Property]] = {
        tab: {p.name: p for p in activity.properties if p.tab == tab}
        for tab in PROPERTY_TABS
    }
    for prop in activity.properties:
        for label, attr in (("visibleWhen", "visible_when"),
                            ("enabledWhen", "enabled_when"),
                            ("requiredWhen", "required_when")):
            rule = getattr(prop, attr, None)
            if not rule:
                continue
            prefix = f"activity {activity.name}: property '{prop.name}' {label}"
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
            if _is_resource_ref_property(activity, target):
                raise ValueError(
                    f"{prefix} references property '{rule.field}', which is a shared-resource "
                    "reference whose value cannot be read by the generated UI code; supported "
                    "controllers are boolean/checkbox, string with a text control and "
                    "combo/enum string properties")
            kind = _property_rule_kind(target)
            supported = (
                kind == "checkbox"
                or (kind == "combo" and target.type == "string")
                or (kind == "text" and target.type == "string")
            )
            if not supported:
                raise ValueError(
                    f"{prefix} references property '{rule.field}', whose control '{kind}' "
                    "cannot drive a conditional rule; supported controllers are "
                    "boolean/checkbox, string with a text control and combo/enum string "
                    "properties (password, spinner, radio and resource references are "
                    "not supported)")
            if kind == "checkbox":
                checks = [(rule.equals, "equals"), (rule.not_equals, "notEquals")]
                checks += [(value, "in") for value in rule.in_values]
                for value, key in checks:
                    if value is not None and str(value).lower() not in ("true", "false"):
                        raise ValueError(
                            f"{prefix} references boolean property '{rule.field}' but "
                            f"{key} must be \"true\" or \"false\", got {value!r}")


# Built-in runtime variants. Anything else must be a template directory.
RUNTIME_VARIANTS = ("sync", "async", "starter")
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


def _parse_activity(raw: dict) -> Activity:
    name = _require_identifier(raw.get("name"), "activity name", lowercased=True)
    kind = raw.get("kind", "sync")
    schema = raw.get("schema", "inline")
    if kind not in ACTIVITY_KINDS:
        raise ValueError(f"activity {name}: kind must be one of {sorted(ACTIVITY_KINDS)}")
    if schema not in SCHEMA_MODES:
        raise ValueError(f"activity {name}: schema must be one of {sorted(SCHEMA_MODES)}")
    resource = raw.get("resource")
    if resource is not None:
        resource = _require_identifier(resource, f"activity {name} resource")
    properties = _parse_properties(raw.get("properties") or raw.get("property"))
    prop_names = {p.name for p in properties}
    for prop in properties:
        source = prop.values_from
        if source and source.property:
            if source.property not in prop_names:
                raise ValueError(f"activity {name}: property {prop.name}: valuesFrom property "
                                 f"'{source.property}' is not declared in this activity")
            if source.property == prop.name:
                raise ValueError(f"activity {name}: property {prop.name}: valuesFrom cannot reference itself")
    activity_obj = Activity(
        name=name,
        description=str(raw.get("description", name)),
        kind=kind,
        schema=schema,
        resource=resource,
        runtime_template=_validate_runtime_template(name, raw.get("runtimeTemplate")),
        properties=properties,
        input=_parse_fields(raw.get("input"), xsd_only=True, owner=f"activity {name}"),
        output=_parse_fields(raw.get("output"), xsd_only=True, owner=f"activity {name}"),
        fault=_parse_fields(raw.get("fault"), xsd_only=True, owner=f"activity {name}"),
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


def _validate_shared_resource_rules(resource: SharedResource) -> None:
    """Reject conditional rules the design generator would silently ignore.

    Rules are generated per form section, for top-level fields that are
    actually rendered. A rule pointing at a field in another section (or at a
    hidden/unknown field) never reaches the generated Java.
    """
    rendered: dict[str, Field] = {}
    top_level: dict[str, Field] = {}
    for f in resource.fields:
        top_level[f.name] = f
        if getattr(f, "hidden", False):
            continue
        if f.type == "array" and f.fields:
            continue  # rendered as a table, not as a form field
        rendered[f.name] = f

    def section(f: Field) -> str:
        return str(getattr(f, "section", "General") or "General")

    def check(f: Field, path: str) -> None:
        for label, attr in (("visibleWhen", "visible_when"),
                            ("enabledWhen", "enabled_when"),
                            ("requiredWhen", "required_when")):
            rule = getattr(f, attr, None)
            if not rule:
                continue
            if rendered.get(f.name) is not f:
                raise ValueError(
                    f"shared resource {resource.name}: field '{path}' declares {label} but is "
                    "not rendered (hidden, nested or an array-of-objects table); conditional "
                    "rules only apply to visible top-level fields")
            target = rendered.get(rule.field)
            if target is None:
                hidden = top_level.get(rule.field)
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
            check(child, f"{path}.{child.name}")

    for f in resource.fields:
        check(f, f.name)


def _parse_shared_resources(raw: list | None, base_dir: Path | None = None) -> list[SharedResource]:
    out = []
    seen: set[str] = set()
    for item in _resolve_items(raw, base_dir or Path('.'), "sharedResource"):
        name = _require_identifier(item.get("name"), "shared resource name", lowercased=True)
        if name in seen:
            raise ValueError(f"duplicate shared resource name '{name}'")
        seen.add(name)
        resource = SharedResource(
            name=name,
            display_name=str(item.get("displayName", name)),
            fields=_parse_fields(item.get("fields"), owner=f"shared resource {name}"),
        )
        _validate_shared_resource_rules(resource)
        out.append(resource)
    return out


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


def load(path: str | Path) -> Descriptor:
    path = Path(path)
    try:
        data = yaml.safe_load(path.read_text()) or {}
    except Exception as e:
        raise ValueError(f"{path}: failed to parse YAML: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"{path}: descriptor root must be a mapping")
    schema_version = data.get("schemaVersion", 1)
    if schema_version not in SUPPORTED_SCHEMA_VERSIONS:
        raise ValueError(f"{path}: unsupported schemaVersion '{schema_version}' (supported: 1)")

    base_dir = path.parent
    p = data.get("palette") or {}
    activity_items = _resolve_items(data.get("activities") or [], base_dir, "activity")
    activities = [_parse_activity(a) for a in activity_items]
    if not activities:
        raise ValueError(f"{path}: descriptor must declare at least one activity")

    names = [a.name for a in activities]
    if len(names) != len(set(names)):
        raise ValueError(f"activity names must be unique: {names}")

    shared = _parse_shared_resources(data.get("sharedResources") or data.get("shared_resources"), base_dir=base_dir)
    # Multiple shared resources are supported (e.g. client + server/listener).
    # Each SR generates its own model/design/runtime feature set.
    shared_names = {r.name for r in shared}
    shared_by_name = {r.name: r for r in shared}
    for a in activities:
        if a.resource and a.resource not in shared_names:
            raise ValueError(
                f"{path}: activity {a.name}: resource '{a.resource}' is not declared under sharedResources"
            )
        # validate per-property resource refs
        for prop in a.properties:
            if prop.resource and prop.resource not in shared_names:
                raise ValueError(
                    f"{path}: activity {a.name}.property '{prop.name}': resource '{prop.resource}' is not declared under sharedResources"
                )
            source = prop.values_from
            if source and source.resource:
                if source.resource not in shared_names:
                    raise ValueError(
                        f"{path}: activity {a.name}.property '{prop.name}': valuesFrom resource "
                        f"'{source.resource}' is not declared under sharedResources")
                resource = shared_by_name[source.resource]
                feature = _flattened_feature_name(resource.fields, source.field or "")
                if feature is None and source.field in _flattened_names(resource.fields):
                    feature = source.field
                if feature is None:
                    raise ValueError(
                        f"{path}: activity {a.name}.property '{prop.name}': valuesFrom field "
                        f"'{source.field}' is not declared on shared resource '{source.resource}' "
                        "(nested paths may only descend through object fields)")
                # Store the EMF attribute the design section reads.
                source.field = feature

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

    palette = Palette(
        name=name,
        display_name=str(p.get("displayName", name)),
        package=package,
        namespace=namespace,
        version=version,
        provider=str(p.get("provider", "Example Corp")),
    )

    demo_app_dir = None
    demo = data.get("demo") or {}
    if demo.get("appDir"):
        demo_app_dir = (path.parent / demo["appDir"]).resolve()

    return Descriptor(
        palette=palette,
        activities=activities,
        shared_resources=shared,
        source=path,
        demo_app_dir=demo_app_dir,
    )
