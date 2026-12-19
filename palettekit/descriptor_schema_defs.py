"""Reusable ``$defs`` builders for the palette descriptor JSON Schema.

Each function returns one schema section; :func:`palettekit.descriptor_schema.
descriptor_schema` assembles them into the full document.
"""
from __future__ import annotations

from .descriptor import FIELD_TYPES

_IDENTIFIER = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*$"}
_FIELD_PATH = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*(\\.[A-Za-z_][A-Za-z0-9_]*)*$"}
_SCALAR = {"type": ["string", "number", "boolean"]}


def _desc(template: dict, description: str) -> dict:
    """Copy a shared schema template and attach its description."""
    return {**template, "description": description}


def _rule_schema() -> dict:
    """Schema for a conditional visibility/enabled/required rule."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "field": {"type": "string",
                      "description": "Name of the controlling field or property in the same section/tab. "
                      "Exactly one of field or name is required."},
            "name": {"type": "string",
                     "description": "Alias of field (field takes precedence when both are set). "
                     "Exactly one of field or name is required."},
            "equals": _desc(_SCALAR,
                            "Match when the controlling value equals this scalar (compared as text; "
                            "against a boolean controller it must be \"true\" or \"false\")."),
            "notEquals": _desc(_SCALAR,
                               "Match when the controlling value does not equal this scalar. "
                               "Alias not_equals."),
            "not_equals": _desc(_SCALAR,
                                "Snake-case alias of notEquals."),
            "in": {"type": "array",
                   "items": _desc(_SCALAR, "One scalar the controlling value may equal."),
                   "description": "Match when the controlling value is one of these scalars."},
            "inValues": {"type": "array",
                         "items": _desc(_SCALAR, "One scalar the controlling value may equal."),
                         "description": "Alias of in."},
            "values": {"type": "array",
                       "items": _desc(_SCALAR, "One scalar the controlling value may equal."),
                       "description": "Alias of in."},
        },
        "anyOf": [{"required": ["field"]}, {"required": ["name"]}],
    }


def _validation_schema() -> dict:
    """Schema for field/property validation bounds and regex settings."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "regex": {"type": "string",
                      "description": "Regular expression checked live against text values; when the "
                      "value does not match, message is shown as the tooltip."},
            "message": {"type": "string",
                        "description": "Tooltip text shown when regex does not match the value."},
            "min": {"type": ["integer", "string"],
                    "description": "Minimum value; sets the spinner lower bound for integer controls."},
            "max": {"type": ["integer", "string"],
                    "description": "Maximum value; sets the spinner upper bound for integer controls."},
        },
    }


def _group_schema() -> dict:
    """Schema for a collapsible field group."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string",
                     "description": "Group identifier; fields with the same group name share one "
                     "collapsible section. A plain string group value is shorthand for "
                     "{name: <string>}."},
            "label": {"type": "string",
                      "description": "Group heading label. Defaults to name."},
            "collapsed": {"type": "boolean",
                          "description": "True starts the group collapsed. Defaults to false."},
        },
    }


def _value_map_schema() -> dict:
    """Schema for a valueMap listening to another field."""
    return {
        "type": "object",
        "properties": {
            "field": {"type": "string",
                      "description": "Name of the field listened to; its current value selects the "
                      "mapped value written into this field."},
            "values": {"type": "object",
                       "additionalProperties": _desc(_SCALAR,
                                                     "Value written into the field for this source value."),
                       "description": "Mapping from source-field values to the values written into "
                       "this field and its model attribute (for example {HTTP: 80, HTTPS: 443})."},
        },
    }


def _value_source_schema() -> dict:
    """Schema for dynamic combo valuesFrom sources."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "property": _desc(_IDENTIFIER,
                              "Another property of the same activity whose value supplies the combo "
                              "values. Exactly one form is used: property, or resource + field."),
            "resource": _desc(_IDENTIFIER,
                              "Shared resource declared under sharedResources whose field supplies the "
                              "combo values; must be paired with field and must not be an abstract "
                              "shared resource for a concrete activity."),
            "field": _desc(_FIELD_PATH,
                           "Field path on resource: dot-separated identifiers descending through nested "
                           "object fields (flattened to the EMF attribute). Must be paired with resource."),
        },
        "oneOf": [
            {"required": ["property"]},
            {"required": ["resource", "field"]},
        ],
    }


def _column_schema() -> dict:
    """Schema for a table column definition."""
    return {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string",
                     "description": "Column name; becomes an attribute of the generated row class. "
                     "Required and unique per table (also ignoring the case of the first letter)."},
            "label": {"type": "string",
                      "description": "Column heading label. Defaults to empty, in which case the "
                      "generated table falls back to a label derived from name."},
            "type": {"enum": ["string", "password", "int", "integer", "long",
                              "short", "boolean", "bool", "double", "float",
                              "decimal"],
                     "description": "Column value type: bool/boolean, decimal, double, float, "
                     "int/integer, long, password, short or string. Defaults to string and picks the "
                     "cell editor (boolean columns get a checkbox editor)."},
            "width": {"type": "integer", "minimum": 20,
                      "description": "Column width in pixels. Omit for the default column width; when "
                      "set it must be a positive integer (schema minimum 20)."},
            "editor": {"enum": ["text", "checkbox"],
                       "description": "Cell editor: text or checkbox. Defaults to empty, inferred from "
                       "type (checkbox for boolean columns, otherwise text)."},
        },
    }


def _field_base_properties() -> dict:
    """Basic field properties: identity, type, label and layout."""
    return {
        "name": _desc(_IDENTIFIER,
                      "Field/element name. Required; an identifier (reserved Java words are "
                      "rejected for shared-resource fields, which become Java fields/getters, but "
                      "allowed for activity input/output/fault schema fields)."),
        "type": {"enum": sorted(FIELD_TYPES),
                 "description": "Field type: " + ", ".join(sorted(FIELD_TYPES)) + ". Defaults to "
                 "string; password and file render as xsd:string in activity schemas. The enum "
                 "key is only supported on string fields."},
        "label": {"type": "string",
                  "description": "Human-readable label shown in the editor. Defaults to the field name."},
        "tooltip": {"type": "string",
                    "description": "Hover text for the field's control. Defaults to empty."},
        "default": _desc(_SCALAR,
                         "Seed value stored in the model (also the EMF attribute default). "
                         "Defaults to empty."),
        "optional": {"type": "boolean",
                     "description": "True makes the field optional: minOccurs=\"0\" in activity "
                     "schemas and a non-required model attribute; for a BW resource-reference "
                     "field it also selects an OPTIONAL_SINGULAR instead of a MANDATORY_SINGULAR "
                     "dependency. Defaults to false."},
        "section": {"type": "string",
                    "description": "Form section grouping the field in the shared-resource editor "
                    "(one generated section class per section). Defaults to General. A field naming "
                    "a customSections entry is a model attribute only, bound by your hand-written "
                    "section class."},
        "group": {"anyOf": [{"type": "string"}, {"$ref": "#/$defs/group"}],
                  "description": "Collapsible group inside the section, or a plain string shorthand "
                  "for {name: <string>}; fields sharing a group name share the group."},
    }


def _field_control_properties() -> dict:
    """Field control, model and conditional-rule properties."""
    return {
        "control": {"enum": ["text", "password", "combo", "checkbox", "spinner", "keyvalue", "file"],
                    "description": "Editor control: checkbox, combo, file, keyvalue, password, "
                    "spinner or text. Inferred from type/enum when omitted (boolean to checkbox, "
                    "integers to spinner, enum strings to a read-only combo, password to a password "
                    "field, otherwise text); keyvalue edits a JSON object string as a name/value table."},
        "enum": {"type": "array", "items": {"type": "string"},
                 "description": "Allowed string values rendered as a read-only combo (string fields only)."},
        "moduleProperty": {"type": "boolean",
                           "description": "True wraps the control with BW's module-property "
                           "chooser. Defaults to true."},
        "module_property": {"type": "boolean",
                            "description": "Snake-case alias of moduleProperty (moduleProperty "
                            "takes precedence when both are set)."},
        "hidden": {"type": "boolean",
                   "description": "True keeps the EMF attribute (saved and loaded) but does not "
                   "render the field in the UI; hidden fields cannot drive conditional rules. "
                   "Defaults to false."},
        "placeholder": {"type": "string",
                        "description": "Hint text shown inside an empty text control. Defaults to empty."},
        "readOnly": {"type": "boolean",
                     "description": "True disables the control; the value still binds and is "
                     "saved. Defaults to false."},
        "priority": {"type": "integer",
                     "description": "Render order within the section: higher values render first "
                     "and declaration order breaks ties. Defaults to 0."},
        "columns": {"type": "array", "items": {"$ref": "#/$defs/column"},
                    "description": "Table column definitions for an array field with nested fields, "
                    "customizing the generated table's labels, widths and cell editors."},
        "visibleWhen": {"$ref": "#/$defs/rule",
                        "description": "Conditional rule: hide this field (and exclude it from the "
                        "layout) unless the rule matches another field in the same section. The "
                        "loader also reads the visible_when, showWhen, show_when and shownWhen "
                        "spellings."},
        "visible_when": {"$ref": "#/$defs/rule",
                         "description": "Snake-case alias of visibleWhen."},
        "shownWhen": {"$ref": "#/$defs/rule",
                      "description": "Alias of visibleWhen (the loader also reads showWhen, "
                      "show_when and visible_when); visibleWhen wins when both are set."},
        "enabledWhen": {"$ref": "#/$defs/rule",
                        "description": "Conditional rule: keep the field visible but "
                        "enable/disable it (recursively) unless the rule matches. Alias enabled_when."},
        "enabled_when": {"$ref": "#/$defs/rule",
                         "description": "Snake-case alias of enabledWhen."},
        "requiredWhen": {"$ref": "#/$defs/rule",
                         "description": "Conditional rule: append \" *\" to the label while the rule "
                         "matches (the field's own optional setting is unchanged). "
                         "Alias required_when."},
        "required_when": {"$ref": "#/$defs/rule",
                          "description": "Snake-case alias of requiredWhen."},
        "validation": {"$ref": "#/$defs/validation",
                       "description": "Validation/bounds: min/max set spinner bounds for integer "
                       "fields; regex is checked live on text fields and message is shown as the "
                       "tooltip on mismatch."},
        "valueMap": {"$ref": "#/$defs/valueMap",
                     "description": "Listen to another field and write the mapped value into this "
                     "field and its model attribute."},
    }


def _field_resource_properties() -> dict:
    """Field properties for BW resource references and nested array fields."""
    return {
        "resourceType": {"type": "string",
                         "description": "QName ({namespace}LocalName) of an external BW shared "
                         "resource shown with the native BW resource picker. Requires "
                         "resourceFileExtension. Aliases resource_type and qname (resourceType "
                         "takes precedence)."},
        "resource_type": {"type": "string",
                          "description": "Snake-case alias of resourceType (resourceType takes "
                          "precedence when both are set)."},
        "qname": {"type": "string",
                  "description": "Alias of resourceType (resourceType takes precedence when both "
                  "are set)."},
        "resourceFileExtension": {"type": "string",
                                  "description": "Native file extension the BW resource picker "
                                  "filters on (for example sslClientResource), declared explicitly "
                                  "rather than guessed from the QName. Required when resourceType "
                                  "is set; may not be set on its own."},
        "resourceViewer": {"enum": ["resource", "identity"],
                           "description": "BW resource viewer: identity (identity-reference "
                           "viewer) or resource (default, named-resource viewer)."},
        "itemName": {"type": "string",
                     "description": "For an array field, the name of the repeating item element "
                     "(the generated container holds a repeating child with this name). Must be "
                     "an identifier."},
        "itemType": {"enum": sorted(FIELD_TYPES - {"object", "array"}),
                     "description": "Scalar item type for an array field without nested fields "
                     "(array and object are not allowed here, and it cannot be combined with "
                     "nested fields). Defaults to string. Allowed: "
                     + ", ".join(sorted(FIELD_TYPES - {"object", "array"})) + "."},
        "fields": {"type": "array", "items": {"$ref": "#/$defs/field"},
                   "description": "Child fields for object or array fields (recursive field objects)."},
    }


def _field_schema() -> dict:
    """Schema for an activity schema field or shared-resource field."""
    properties = {
        **_field_base_properties(),
        **_field_control_properties(),
        **_field_resource_properties(),
    }
    return {"type": "object", "required": ["name"], "properties": properties}


def _property_identity_properties() -> dict:
    """Property identity, type, default and tab properties."""
    return {
        "name": _desc(_IDENTIFIER,
                      "Property name; becomes the EMF feature and the get<Name>() runtime "
                      "accessor. Required, unique per activity, an identifier and not a reserved "
                      "Java word."),
        "label": {"type": "string",
                  "description": "Human-readable label shown next to the control (for a button "
                  "control it is the button text). Defaults to the property name."},
        "type": {"enum": ["string", "password", "int", "integer", "long", "short",
                          "boolean", "bool", "double", "float", "decimal",
                          "resourceref", "resource", "sharedresource"],
                 "description": "Property type: bool/boolean, decimal, double, float, int/integer, "
                 "long, password, short or string, or a shared-resource reference (resourceref, "
                 "resource, sharedresource - normalized to string with a resource binding). "
                 "Defaults to string; enum/options only for string properties."},
        "default": _desc(_SCALAR,
                         "Initial model value. Defaults to empty. A table control may not declare "
                         "one (rows start empty) and a button has no value at all."),
        "tooltip": {"type": "string",
                    "description": "Hover text for the control (for a button, the button's hover "
                    "text). Defaults to empty."},
        "tab": _desc(_IDENTIFIER,
                     "Tab placement: general (default) or advanced (the Advanced tab is generated "
                     "only when at least one property uses it), or the name of a declared customTab "
                     "(a model-only property bound by your hand-written section). Any other value "
                     "is rejected."),
        "moduleProperty": {"type": "boolean",
                           "description": "True wraps the control with BW's native module-property "
                           "binding. Defaults to true, except radio, datetime, table, "
                           "activityReference and button controls default to false; an explicit "
                           "true is rejected for datetime/table/activityReference, renders radio "
                           "as a combo, and any moduleProperty key on a button is rejected."},
        "module_property": {"type": "boolean",
                            "description": "Snake-case alias of moduleProperty (moduleProperty "
                            "takes precedence when both are set)."},
    }


def _property_resource_properties() -> dict:
    """Property shared-resource binding properties."""
    return {
        "resource": {"type": "string",
                     "description": "Name of a declared shared resource this property binds. "
                     "Alias resourceRef (resource takes precedence). The first general property "
                     "also binds implicitly when the activity declares resource and sets no "
                     "explicit control/enum/valuesFrom."},
        "resourceRef": {"type": "string",
                        "description": "Alias of resource (resource takes precedence when both "
                        "are set)."},
        "resourceType": {"type": "string",
                         "description": "QName ({namespace}LocalName) of an external BW shared "
                         "resource this property references. Aliases resource_type and qname "
                         "(resourceType takes precedence)."},
        "resource_type": {"type": "string",
                          "description": "Snake-case alias of resourceType (resourceType takes "
                          "precedence when both are set)."},
        "qname": {"type": "string",
                  "description": "Alias of resourceType (resourceType takes precedence when both "
                  "are set)."},
    }


def _property_control_properties() -> dict:
    """Property control, picker, values and validation properties."""
    return {
        "control": {"enum": ["text", "password", "combo", "checkbox", "radio", "spinner",
                             "file", "directory", "datetime", "table",
                             "activityReference", "button"],
                    "description": "Editor control: activityReference, button, checkbox, combo, "
                    "datetime, directory, file, password, radio, spinner, table or text. Inferred "
                    "when omitted (boolean to checkbox, int/integer/short to spinner, "
                    "enum/valuesFrom to combo, password to password, otherwise text); button is "
                    "never inferred, is not a model property, renders a push button calling your "
                    "logic/design handler, and allows only name/label/tooltip/tab/visibleWhen/"
                    "enabledWhen."},
        "fileExtensions": {"type": "array", "items": {"type": "string"},
                           "description": "File-dialog filter patterns for the file control only "
                           "(for example [\"*.json\", \"*.xml\"] or [\"*.*\"]); rejected on any other "
                           "control. Defaults to empty."},
        "fileDialogTitle": {"type": "string",
                            "description": "Picker dialog title for file and directory controls; "
                            "defaults to the property label. Rejected on non-picker controls."},
        "columns": {"type": "array", "items": {"$ref": "#/$defs/column"},
                    "description": "Column definitions for the table control; required and "
                    "non-empty for table, rejected on every other control."},
        "activityFilter": {"type": "array", "items": {"type": "string"},
                           "description": "Activity type names the activityReference picker "
                           "accepts; omit or leave empty to accept every activity. Only valid "
                           "with control activityReference."},
        "enum": {"type": "array", "items": {"type": "string"},
                 "description": "Static allowed values for a combo or radio control (string "
                 "properties only; do not combine with valuesFrom)."},
        "options": {"type": "array", "items": {"type": "string"},
                    "description": "Alias of enum (enum takes precedence when both are set); "
                    "static combo/radio values for string properties."},
        "valuesFrom": {"$ref": "#/$defs/valueSource",
                       "description": "Dynamic combo values from another property of the same "
                       "activity ({property: <name>}) or from a shared-resource field "
                       "({resource: <name>, field: <path>}, field may be a dotted path through "
                       "nested object fields). Combo controls only; not combined with enum. The "
                       "loader also accepts a bare property-name string, which the schema does "
                       "not."},
        "validation": {"$ref": "#/$defs/validation",
                       "description": "Bounds for spinner controls ({min, max}); must be a "
                       "mapping when present."},
    }


def _property_rule_properties() -> dict:
    """Property conditional-rule properties."""
    return {
        "visibleWhen": {"$ref": "#/$defs/rule",
                        "description": "Conditional rule: hide the property's whole row unless "
                        "the rule matches another property in the same tab. The loader also reads "
                        "the visible_when, showWhen, show_when and shownWhen spellings; buttons "
                        "may be targets."},
        "visible_when": {"$ref": "#/$defs/rule",
                         "description": "Snake-case alias of visibleWhen."},
        "showWhen": {"$ref": "#/$defs/rule",
                     "description": "Alias of visibleWhen (the loader also reads show_when and "
                     "shownWhen)."},
        "shownWhen": {"$ref": "#/$defs/rule",
                      "description": "Alias of visibleWhen (the loader also reads showWhen, "
                      "show_when and visible_when); visibleWhen wins when both are set."},
        "enabledWhen": {"$ref": "#/$defs/rule",
                        "description": "Conditional rule: enable/disable the property "
                        "(recursively) unless the rule matches. Alias enabled_when; buttons may "
                        "be targets."},
        "enabled_when": {"$ref": "#/$defs/rule",
                         "description": "Snake-case alias of enabledWhen."},
        "requiredWhen": {"$ref": "#/$defs/rule",
                         "description": "Conditional rule: append \" *\" to the label while the "
                         "rule matches. Alias required_when; rejected on buttons, which have no label."},
        "required_when": {"$ref": "#/$defs/rule",
                          "description": "Snake-case alias of requiredWhen."},
    }


def _property_schema() -> dict:
    """Schema for an activity property."""
    properties = {
        **_property_identity_properties(),
        **_property_resource_properties(),
        **_property_control_properties(),
        **_property_rule_properties(),
    }
    return {"type": "object", "required": ["name"], "properties": properties}


def _documentation_link_schema() -> dict:
    """Schema for a palette documentation link."""
    return {
        "type": "object",
        "required": ["label", "url"],
        "additionalProperties": False,
        "properties": {
            "label": {"type": "string",
                      "description": "Link text shown in the generated user guide. Required and non-empty."},
            "url": {"type": "string", "pattern": "^https?://\\S+$",
                    "description": "Link target; must be an http or https URL with a host. Required."},
        },
    }


def _documentation_schema() -> dict:
    """Schema for palette documentation (overview and links)."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "overview": {"type": "string",
                         "description": "Introductory text shown on the generated user guide's home "
                         "page. Defaults to empty."},
            "links": {"type": "array", "items": {"$ref": "#/$defs/documentationLink"},
                      "description": "External links shown in the generated user guide; each entry "
                      "requires a label and an http/https url. Defaults to empty."},
        },
    }


def _custom_tab_schema() -> dict:
    """Schema for a custom activity property tab."""
    return {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Tab name: a Java identifier, unique per activity (case-insensitively); "
                          "General, Advanced, Input and Output are reserved. The hand-written section "
                          "class is <Activity><Name>Section under logic/design/."),
            "label": {"type": "string",
                      "description": "Tab label shown in the editor. Defaults to name."},
        },
    }


def _schema_ref_schema() -> dict:
    """Schema for an external XSD/WSDL schema import."""
    return {
        "type": "object",
        "required": ["file"],
        "additionalProperties": False,
        "properties": {
            "file": {"type": "string", "minLength": 1,
                     "description": "XSD or WSDL file holding the imported schema, relative to "
                     "palette.yaml (an absolute path is kept as-is); must exist when the descriptor "
                     "loads. Required and non-empty."},
            "element": {"type": "string", "minLength": 1,
                        "description": "Global element name whose complex type becomes the field list "
                        "(in an XSD, or a WSDL's inline types schemas). Exactly one of element or "
                        "message is required."},
            "message": {"type": "string", "minLength": 1,
                        "description": "WSDL message name whose single element-typed part names the "
                        "root element; type-typed or multi-part messages are rejected, and message "
                        "on an XSD file is rejected. Exactly one of element or message is required."},
        },
        "oneOf": [
            {"required": ["element"]},
            {"required": ["message"]},
        ],
    }


def _custom_section_schema() -> dict:
    """Schema for a custom shared-resource form section."""
    return {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Section name: a Java identifier, unique per shared resource "
                          "(case-insensitively); General is reserved (the generated main section). "
                          "The hand-written class is <Resource><Name>Section under logic/design/; a "
                          "name whose class would also be generated (main, scalar, table or "
                          "test-connection) is rejected as a clash."),
            "label": {"type": "string",
                      "description": "Section header label. Defaults to name."},
        },
    }


def _test_connection_schema() -> dict:
    """Schema for the shared-resource test-connection button."""
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "label": {"type": "string",
                      "description": "Test Connection button text (also the section header). Defaults "
                      "to \"Test Connection\"; must be non-empty when set, and label is the only "
                      "allowed key."},
        },
    }
