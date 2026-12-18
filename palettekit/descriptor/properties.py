"""Parse and validate activity properties."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dataclass_field

from .constants import (
    _BUTTON_ALLOWED_KEYS,
    _FILE_EXTENSION,
    _TABLE_COLUMN_KEYS,
    BUTTON_PROPERTY_CONTROLS,
    PICKER_PROPERTY_CONTROLS,
    PROPERTY_CONTROLS,
    PROPERTY_TABS,
    PROPERTY_TYPES,
    SPINNER_PROPERTY_TYPES,
    TABLE_COLUMN_TYPES,
    TABLE_REF_PROPERTY_CONTROLS,
)
from .model import Property, TableColumn, ValueSource
from .validation import (
    _parse_rule,
    _parse_visible_when,
    _require_identifier,
    _validate_resource_reference,
)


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
