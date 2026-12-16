"""Machine-readable JSON Schema for palette descriptors.

This is the canonical vocabulary: CLI validation output, editor
autocomplete, the designer UI and (later) MCP tool descriptions can all
consume it instead of re-declaring the supported keys.

Every property carries a ``description`` (consumed by
``palettekit/docgen_reference.py`` to render ``docs/DESCRIPTOR-REFERENCE.md``
and by editors/UI as help text). Descriptions describe what the loader in
:mod:`palettekit.descriptor` does with the key; adding one never changes
validation behaviour (types, required lists and enums stay as they were).
"""
from __future__ import annotations

import json

from .descriptor import ACTIVITY_KIND_ALIASES, ACTIVITY_KINDS, FIELD_TYPES, SCHEMA_MODES

_IDENTIFIER = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*$"}
_FIELD_PATH = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*(\\.[A-Za-z_][A-Za-z0-9_]*)*$"}
_SCALAR = {"type": ["string", "number", "boolean"]}


def _desc(template: dict, description: str) -> dict:
    """Copy a shared schema template and attach its description."""
    return {**template, "description": description}


def descriptor_schema() -> dict:
    rule = {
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
    validation = {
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
    group = {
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
    value_map = {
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
    value_source = {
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
    column = {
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
    field = {
        "type": "object",
        "required": ["name"],
        "properties": {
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
        },
    }
    prop = {
        "type": "object",
        "required": ["name"],
        "properties": {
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
        },
    }
    documentation_link = {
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
    documentation = {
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
    custom_tab = {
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
    schema_ref = {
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
    custom_section = {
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
    test_connection = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "label": {"type": "string",
                      "description": "Test Connection button text (also the section header). Defaults "
                      "to \"Test Connection\"; must be non-empty when set, and label is the only "
                      "allowed key."},
        },
    }
    activity = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Activity type name; becomes the bw.<palette>.<activity> activity ID, the "
                          "generated class prefixes and the schema element names. Must be an "
                          "identifier and not a reserved Java word (case-insensitively)."),
            "abstract": {"type": "boolean",
                         "description": "True marks a template-only entry: validated at load "
                         "(including properties or fields only a descendant uses) but never "
                         "generated - no bundles, registration entries, logic stubs, plan or docs "
                         "pages. An abstract entry that is never extended is allowed and simply "
                         "unused. Defaults to false."},
            "extends": _desc(_IDENTIFIER,
                             "Name of a single parent activity in the same palette to inherit from "
                             "(single inheritance; chains such as A <- B <- C work). The child keeps "
                             "its own name, inherits unset scalar keys, and properties/input/output/"
                             "fault/customTabs merge by entry name. A child kind that contradicts "
                             "the parent's effective kind is rejected."),
            "description": {"type": "string",
                            "description": "Short palette tooltip for the activity. Defaults to the "
                            "activity name."},
            "documentation": {"type": "string",
                              "description": "Longer description (a plain string) shown under "
                              "description on the activity's generated-docs page; used only by the "
                              "HTML user guide. Defaults to empty."},
            "kind": {"enum": sorted(ACTIVITY_KINDS | set(ACTIVITY_KIND_ALIASES)),
                     "description": "Activity kind: async, signalin (aliases signal-in and signal_in, "
                     "normalized to signalin), starter (event source) or sync. Defaults to sync."},
            "schema": {"enum": sorted(SCHEMA_MODES),
                       "description": "Schema mode: dynamic (elements are selected at design time in "
                       "the Input/Output Editor; editor artifacts are generated) or inline (the "
                       "input/output/fault lists are the schema). Defaults to inline."},
            "resource": _desc(_IDENTIFIER,
                              "Name of a declared shared resource this activity binds; available for "
                              "every kind. Binding directly to an abstract shared resource is rejected."),
            "icon": {"type": "string",
                     "description": "PNG path (relative to palette.yaml or absolute) replacing the "
                     "generated placeholder activity icon; must exist, have a PNG signature and be "
                     "at most 1 MiB."},
            "runtimeTemplate": {"type": "string",
                                "description": "Runtime template override: a built-in variant (async, "
                                "signalin, starter, sync) or the path/name of an existing template "
                                "directory; any other value fails loading. Defaults to the kind's "
                                "built-in template."},
            "customTabs": {"type": "array", "items": {"$ref": "#/$defs/customTab"},
                           "description": "Extra hand-written property tabs (see customTab). "
                           "Properties with tab set to a custom tab name are model-only and bound by "
                           "your hand-written section class under logic/design/."},
            "property": {"anyOf": [{"$ref": "#/$defs/property"},
                                   {"type": "array", "items": {"$ref": "#/$defs/property"}}],
                         "description": "Activity properties: a single property mapping or a list "
                         "(alias spelling of properties; properties takes precedence when both are "
                         "set)."},
            "properties": {"anyOf": [{"$ref": "#/$defs/property"},
                                     {"type": "array", "items": {"$ref": "#/$defs/property"}}],
                           "description": "Activity properties shown on the General and Advanced tabs "
                           "(or model-only on a custom tab): a single mapping or a list."},
            "input": {"type": "array", "items": {"$ref": "#/$defs/field"},
                      "description": "Input schema fields; mutually exclusive with inputSchema. A "
                      "starter activity has no input (its output is the event payload)."},
            "output": {"type": "array", "items": {"$ref": "#/$defs/field"},
                       "description": "Output schema fields; mutually exclusive with outputSchema."},
            "fault": {"type": "array", "items": {"$ref": "#/$defs/field"},
                      "description": "Fault schema fields carried by an exception thrown from the "
                      "activity logic; mutually exclusive with faultSchema."},
            "inputSchema": {"$ref": "#/$defs/schemaRef",
                            "description": "Import the input fields from an external XSD/WSDL file "
                            "instead of listing them inline (file plus element or message; see "
                            "schemaRef). Mutually exclusive with input; converted to inline fields "
                            "at load time."},
            "outputSchema": {"$ref": "#/$defs/schemaRef",
                             "description": "Import the output fields from an external XSD/WSDL file "
                             "instead of listing them inline. Mutually exclusive with output."},
            "faultSchema": {"$ref": "#/$defs/schemaRef",
                            "description": "Import the fault fields from an external XSD/WSDL file "
                            "instead of listing them inline. Mutually exclusive with fault."},
        },
    }
    shared_resource = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Shared-resource type name that activities reference with resource: <name>. "
                          "Must be an identifier, unique in the palette, and not a reserved Java word "
                          "(case-insensitively)."),
            "abstract": {"type": "boolean",
                         "description": "True marks a template-only entry: validated at load but "
                         "never generated. Defaults to false."},
            "extends": _desc(_IDENTIFIER,
                             "Name of a single parent shared resource in the same palette to inherit "
                             "from (single inheritance; chains work). Fields and customSections merge "
                             "by entry name; unset scalar keys are inherited."),
            "displayName": {"type": "string",
                            "description": "Editor title/label for the shared resource. Defaults to name."},
            "display_name": {"type": "string",
                             "description": "Snake-case alias of displayName (displayName wins when "
                             "both are set)."},
            "icon": {"type": "string",
                     "description": "PNG path (relative to palette.yaml or absolute) replacing the "
                     "generated placeholder shared-resource icons (the 16/48 design slots); must "
                     "exist, have a PNG signature and be at most 1 MiB."},
            "customSections": {"type": "array", "items": {"$ref": "#/$defs/customSection"},
                               "description": "Extra hand-written form sections (see customSection). "
                               "Fields naming a custom section are model attributes only, bound by "
                               "your hand-written section class under logic/design/."},
            "testConnection": {"anyOf": [{"type": "boolean"},
                                         {"$ref": "#/$defs/testConnection"}],
                               "description": "Design-time Test Connection button in the "
                               "shared-resource editor: true, false (the default when absent), or "
                               "{label: <button text>} (a testConnection object). Requires at least "
                               "one field; clicking runs your logic/design/<Resource>ConnectionTester "
                               "off the UI thread."},
            "fields": {"type": "array", "items": {"$ref": "#/$defs/field"},
                       "description": "Resource fields driving the EMF model, the runtime getters and "
                       "the generated design UI."},
        },
    }
    palette = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Palette identifier and class/bundle prefix; lower-cased into activity IDs "
                          "(bw.<name>.<activity>), bundle segments and Java package segments. Must "
                          "be an identifier and not a reserved Java word (case-insensitively)."),
            "displayName": {"type": "string",
                            "description": "Human-readable palette label shown in the Studio palette "
                            "drawer. Defaults to name."},
            "display_name": {"type": "string",
                             "description": "Snake-case alias of displayName (displayName wins when "
                             "both are set)."},
            "package": {"type": "string",
                        "description": "Java package and Eclipse bundle prefix (dot-separated "
                        "identifiers). The loader requires it, although the schema's required list "
                        "names only name."},
            "namespace": {"type": "string",
                          "description": "EMF package URI and base of each activity schema "
                          "namespace. Defaults to http://ns.example.com/bw/palette/<name lower-cased>."},
            "version": {"type": "string",
                        "description": "Bundle base version in major[.minor[.micro[.qualifier]]] "
                        "form (for example 1.0.0); a build timestamp qualifier is appended at build "
                        "time. Defaults to 1.0.0."},
            "provider": {"type": "string",
                         "description": "Vendor name written into bundle/feature metadata. Defaults "
                         "to Example Corp."},
            "icon": {"type": "string",
                     "description": "PNG path (relative to palette.yaml or absolute) used for the "
                     "palette drawer icon; must exist, have a PNG signature and be at most 1 MiB. "
                     "Without it, generated placeholder icons are used."},
            "documentation": {"$ref": "#/$defs/documentation",
                              "description": "Palette documentation for the generated HTML user "
                              "guide (overview text and external links); merged with the top-level "
                              "documentation key (the nested overview wins, links combine)."},
        },
    }
    demo = {
        "type": "object",
        "properties": {
            "appDir": {"type": "string",
                       "description": "Folder (relative to palette.yaml or absolute) holding the "
                       "sample BW application and .application project; build copies it into the "
                       "demo archive and palettekit test reads its .bwt tests."},
            "app_dir": {"type": "string",
                        "description": "Snake-case alias of appDir (appDir wins when both are set)."},
        },
    }
    ref = {
        "type": "object",
        "required": ["ref"],
        "additionalProperties": False,
        "properties": {"ref": {"type": "string",
                                "description": "Path (relative to palette.yaml, or absolute) to a YAML "
                                "file holding one activity or shared-resource entry; the file's "
                                "mapping replaces this entry (a wrapping activity/sharedResource key "
                                "is unwrapped)."}},
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://palettekit.dev/schema/palette-descriptor.json",
        "title": "PaletteKit palette descriptor",
        "description": "Palette descriptor (palette.yaml): palette identity, activities, shared "
        "resources and optional demo/documentation. The canonical vocabulary consumed by "
        "validation, editor autocomplete, the designer UI and generated documentation.",
        "type": "object",
        "required": ["palette", "activities"],
        "properties": {
            "schemaVersion": {"type": ["integer", "string"],
                              "description": "Descriptor format version. Only version 1 is "
                              "supported (1, \"1\" and \"1.0\" load); anything else fails loading. "
                              "Defaults to 1 when omitted."},
            "palette": {"$ref": "#/$defs/palette",
                        "description": "Palette identity: name, package and display settings for "
                        "the whole plugin. Required."},
            "documentation": {"$ref": "#/$defs/documentation",
                              "description": "Top-level palette documentation (overview and links) "
                              "for the generated HTML user guide; merged with palette.documentation, "
                              "where the nested overview wins and links combine without duplicates."},
            "demo": {"$ref": "#/$defs/demo",
                     "description": "Optional demo BW application location read by build and "
                     "palettekit test."},
            "sharedResources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
                "description": "Shared resources activities can bind to. Each entry is either an "
                "inline sharedResource or a ref to a YAML file containing one.",
            },
            "shared_resources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
                "description": "Snake-case alias of sharedResources; the loader reads "
                "sharedResources first and falls back to this spelling.",
            },
            "activities": {
                "type": "array",
                "minItems": 1,
                "items": {"oneOf": [ref, {"$ref": "#/$defs/activity"}]},
                "description": "Activities the palette generates; at least one entry is required. "
                "Each entry is either an inline activity or a ref to a YAML file containing one.",
            },
        },
        "$defs": {
            "rule": rule,
            "validation": validation,
            "group": group,
            "valueMap": value_map,
            "valueSource": value_source,
            "column": column,
            "field": field,
            "property": prop,
            "customTab": custom_tab,
            "customSection": custom_section,
            "testConnection": test_connection,
            "schemaRef": schema_ref,
            "activity": activity,
            "sharedResource": shared_resource,
            "palette": palette,
            "demo": demo,
            "documentation": documentation,
            "documentationLink": documentation_link,
        },
    }


def schema_json(indent: int = 2) -> str:
    return json.dumps(descriptor_schema(), indent=indent) + "\n"


def semantic_errors(data: dict) -> list[str]:
    """Validate a parsed descriptor against the schema (empty when unavailable)."""
    try:
        import jsonschema
    except ImportError:
        return []
    validator = jsonschema.Draft202012Validator(descriptor_schema())
    errors = sorted(validator.iter_errors(data),
                    key=lambda e: [str(p) for p in e.absolute_path])
    out = []
    for error in errors:
        where = "/".join(str(p) for p in error.absolute_path) or "(root)"
        out.append(f"{where}: {error.message}")
    return out


# Keys the loader reads that are deliberately not part of the JSON Schema (the
# designer UI renders from the schema, so legacy aliases stay out of it).
# tests/test_findings_pr1.py checks that every key descriptor.py reads is in
# the schema or here.
ACCEPTED_ALIASES = frozenset({
    "showWhen", "show_when", "visible_when", "enabled_when", "required_when",
})


def unknown_keys(data: dict) -> list[str]:
    """Warn about keys the descriptor schema does not define.

    The schema itself stays permissive (legacy aliases, forward compatibility),
    so unknown keys are warnings, not errors. They usually mean a typo such as
    ``optionnal`` that would otherwise be ignored without a trace.
    """
    import difflib

    schema = descriptor_schema()
    defs = schema["$defs"]
    warnings: list[str] = []

    def resolve(node: dict) -> list[dict]:
        if "$ref" in node:
            return resolve(defs[node["$ref"].rsplit("/", 1)[-1]])
        out = []
        for key in ("oneOf", "anyOf"):
            for sub in node.get(key, []):
                out.extend(resolve(sub))
        if "properties" in node:
            out.append(node)
        return out

    def walk(value, node: dict, path: str) -> None:
        candidates = resolve(node)
        if isinstance(value, dict):
            objects = [c for c in candidates if "properties" in c]
            if not objects:
                return
            known: set[str] = set(ACCEPTED_ALIASES)
            for c in objects:
                known |= set(c["properties"])
            for key, child in value.items():
                if key not in known:
                    hint = difflib.get_close_matches(key, sorted(known), n=1)
                    suffix = f" (did you mean '{hint[0]}'?)" if hint else ""
                    warnings.append(f"{path + '/' if path else ''}{key}: unknown key{suffix}")
                    continue
                for c in objects:
                    if key in c["properties"]:
                        walk(child, c["properties"][key], f"{path + '/' if path else ''}{key}")
                        break
        elif isinstance(value, list):
            items = node.get("items")
            if items is None:
                for c in resolve(node):
                    if "items" in c:
                        items = c["items"]
                        break
            if items is None:
                # anyOf [object, array-of-object]: descend with the array branch
                for key in ("anyOf", "oneOf"):
                    for sub in node.get(key, []):
                        if sub.get("type") == "array" and "items" in sub:
                            items = sub["items"]
            if items is not None:
                for i, child in enumerate(value):
                    walk(child, items, f"{path}[{i}]")

    if isinstance(data, dict):
        walk(data, schema, "")
    return warnings
