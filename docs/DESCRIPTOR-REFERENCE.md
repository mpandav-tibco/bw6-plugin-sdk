# Descriptor key reference

Generated from the descriptor JSON Schema - the vocabulary used to validate `palette.yaml`.

The prose guide is [DESCRIPTOR.md](DESCRIPTOR.md); this page is the generated per-object key table for the same vocabulary. `Type` resolves nested objects to their section below. `Required` follows the JSON Schema required lists (`Yes*` marks keys an anyOf/oneOf branch requires). `Default` is the value the descriptor loader applies when the key is omitted (`—` means there is no implicit default, the value is inferred, or the key is simply absent). Where the loader reads a spelling the schema does not list - or ignores one it does - the description says so.

## Descriptor

Palette descriptor (palette.yaml): palette identity, activities, shared resources and optional demo/documentation. The canonical vocabulary consumed by validation, editor autocomplete, the designer UI and generated documentation.

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `schemaVersion` | integer \| string | No | — | `1` | Descriptor format version. Only version 1 is supported (1, "1" and "1.0" load); anything else fails loading. Defaults to 1 when omitted. |
| `palette` | [palette](#palette) | Yes | — | — | Palette identity: name, package and display settings for the whole plugin. Required. |
| `documentation` | [documentation](#documentation) | No | — | — | Top-level palette documentation (overview and links) for the generated HTML user guide; merged with palette.documentation, where the nested overview wins and links combine without duplicates. |
| `demo` | [demo](#demo) | No | — | — | Optional demo BW application location read by build and palettekit test. |
| `sharedResources` | array&lt;[ref entry](#ref-entry) \| [sharedResource](#sharedresource)> | No | — | `[]` | Shared resources activities can bind to. Each entry is either an inline sharedResource or a ref to a YAML file containing one. |
| `shared_resources` | array&lt;[ref entry](#ref-entry) \| [sharedResource](#sharedresource)> | No | — | `[]` | Snake-case alias of sharedResources; the loader reads sharedResources first and falls back to this spelling. |
| `activities` | array&lt;[ref entry](#ref-entry) \| [activity](#activity)> | Yes | >= 1 item(s) | — | Activities the palette generates; at least one entry is required. Each entry is either an inline activity or a ref to a YAML file containing one. |

## palette

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Palette identifier and class/bundle prefix; lower-cased into activity IDs (bw.&lt;name>.&lt;activity>), bundle segments and Java package segments. Must be an identifier and not a reserved Java word (case-insensitively). |
| `displayName` | string | No | — | `name` | Human-readable palette label shown in the Studio palette drawer. Defaults to name. |
| `display_name` | string | No | — | — | Snake-case alias of displayName (displayName wins when both are set). |
| `package` | string | No | — | — | Java package and Eclipse bundle prefix (dot-separated identifiers). The loader requires it, although the schema's required list names only name. |
| `namespace` | string | No | — | `http://ns.example.com/bw/palette/<name lower-cased>` | EMF package URI and base of each activity schema namespace. Defaults to http://ns.example.com/bw/palette/&lt;name lower-cased>. |
| `version` | string | No | — | `1.0.0` | Bundle base version in major[.minor[.micro[.qualifier]]] form (for example 1.0.0); a build timestamp qualifier is appended at build time. Defaults to 1.0.0. |
| `provider` | string | No | — | `Example Corp` | Vendor name written into bundle/feature metadata. Defaults to Example Corp. |
| `icon` | string | No | — | — | PNG path (relative to palette.yaml or absolute) used for the palette drawer icon; must exist, have a PNG signature and be at most 1 MiB. Without it, generated placeholder icons are used. |
| `documentation` | [documentation](#documentation) | No | — | — | Palette documentation for the generated HTML user guide (overview text and external links); merged with the top-level documentation key (the nested overview wins, links combine). |

## documentation

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `overview` | string | No | — | `""` | Introductory text shown on the generated user guide's home page. Defaults to empty. |
| `links` | array&lt;[documentationLink](#documentationlink)> | No | — | `[]` | External links shown in the generated user guide; each entry requires a label and an http/https url. Defaults to empty. |

## documentationLink

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `label` | string | Yes | — | — | Link text shown in the generated user guide. Required and non-empty. |
| `url` | string | Yes | `^https?://\S+$` | — | Link target; must be an http or https URL with a host. Required. |

## demo

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `appDir` | string | No | — | — | Folder (relative to palette.yaml or absolute) holding the sample BW application and .application project; build copies it into the demo archive and palettekit test reads its .bwt tests. |
| `app_dir` | string | No | — | — | Snake-case alias of appDir (appDir wins when both are set). |

## activity

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Activity type name; becomes the bw.&lt;palette>.&lt;activity> activity ID, the generated class prefixes and the schema element names. Must be an identifier and not a reserved Java word (case-insensitively). |
| `abstract` | boolean | No | — | `false` | True marks a template-only entry: validated at load (including properties or fields only a descendant uses) but never generated - no bundles, registration entries, logic stubs, plan or docs pages. An abstract entry that is never extended is allowed and simply unused. Defaults to false. |
| `extends` | string | No | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Name of a single parent activity in the same palette to inherit from (single inheritance; chains such as A &lt;- B &lt;- C work). The child keeps its own name, inherits unset scalar keys, and properties/input/output/fault/customTabs merge by entry name. A child kind that contradicts the parent's effective kind is rejected. |
| `description` | string | No | — | `name` | Short palette tooltip for the activity. Defaults to the activity name. |
| `documentation` | string | No | — | `""` | Longer description (a plain string) shown under description on the activity's generated-docs page; used only by the HTML user guide. Defaults to empty. |
| `kind` | string | No | `async`, `signal-in`, `signal_in`, `signalin`, `starter`, `sync` | `sync` | Activity kind: async, signalin (aliases signal-in and signal_in, normalized to signalin), starter (event source) or sync. Defaults to sync. |
| `schema` | string | No | `dynamic`, `inline` | `inline` | Schema mode: dynamic (elements are selected at design time in the Input/Output Editor; editor artifacts are generated) or inline (the input/output/fault lists are the schema). Defaults to inline. |
| `resource` | string | No | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Name of a declared shared resource this activity binds; available for every kind. Binding directly to an abstract shared resource is rejected. |
| `icon` | string | No | — | — | PNG path (relative to palette.yaml or absolute) replacing the generated placeholder activity icon; must exist, have a PNG signature and be at most 1 MiB. |
| `runtimeTemplate` | string | No | — | — | Runtime template override: a built-in variant (async, signalin, starter, sync) or the path/name of an existing template directory; any other value fails loading. Defaults to the kind's built-in template. |
| `customTabs` | array&lt;[customTab](#customtab)> | No | — | `[]` | Extra hand-written property tabs (see customTab). Properties with tab set to a custom tab name are model-only and bound by your hand-written section class under logic/design/. |
| `property` | [property](#property) \| array&lt;[property](#property)> | No | — | `[]` | Activity properties: a single property mapping or a list (alias spelling of properties; properties takes precedence when both are set). |
| `properties` | [property](#property) \| array&lt;[property](#property)> | No | — | `[]` | Activity properties shown on the General and Advanced tabs (or model-only on a custom tab): a single mapping or a list. |
| `input` | array&lt;[field](#field)> | No | — | `[]` | Input schema fields; mutually exclusive with inputSchema. A starter activity has no input (its output is the event payload). |
| `output` | array&lt;[field](#field)> | No | — | `[]` | Output schema fields; mutually exclusive with outputSchema. |
| `fault` | array&lt;[field](#field)> | No | — | `[]` | Fault schema fields carried by an exception thrown from the activity logic; mutually exclusive with faultSchema. |
| `inputSchema` | [schemaRef](#schemaref) | No | — | — | Import the input fields from an external XSD/WSDL file instead of listing them inline (file plus element or message; see schemaRef). Mutually exclusive with input; converted to inline fields at load time. |
| `outputSchema` | [schemaRef](#schemaref) | No | — | — | Import the output fields from an external XSD/WSDL file instead of listing them inline. Mutually exclusive with output. |
| `faultSchema` | [schemaRef](#schemaref) | No | — | — | Import the fault fields from an external XSD/WSDL file instead of listing them inline. Mutually exclusive with fault. |

## property

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Property name; becomes the EMF feature and the get&lt;Name>() runtime accessor. Required, unique per activity, an identifier and not a reserved Java word. |
| `label` | string | No | — | `name` (button text for control button) | Human-readable label shown next to the control (for a button control it is the button text). Defaults to the property name. |
| `type` | string | No | `string`, `password`, `int`, `integer`, `long`, `short`, `boolean`, `bool`, `double`, `float`, `decimal`, `resourceref`, `resource`, `sharedresource` | `string` | Property type: bool/boolean, decimal, double, float, int/integer, long, password, short or string, or a shared-resource reference (resourceref, resource, sharedresource - normalized to string with a resource binding). Defaults to string; enum/options only for string properties. |
| `default` | string \| number \| boolean | No | — | `""` | Initial model value. Defaults to empty. A table control may not declare one (rows start empty) and a button has no value at all. |
| `tooltip` | string | No | — | `""` | Hover text for the control (for a button, the button's hover text). Defaults to empty. |
| `tab` | string | No | `^[A-Za-z_][A-Za-z0-9_]*$` | `general` | Tab placement: general (default) or advanced (the Advanced tab is generated only when at least one property uses it), or the name of a declared customTab (a model-only property bound by your hand-written section). Any other value is rejected. |
| `moduleProperty` | boolean | No | — | `true` (`false` for radio/datetime/table/activityReference/button controls) | True wraps the control with BW's native module-property binding. Defaults to true, except radio, datetime, table, activityReference and button controls default to false; an explicit true is rejected for datetime/table/activityReference, renders radio as a combo, and any moduleProperty key on a button is rejected. |
| `module_property` | boolean | No | — | `true` (`false` for radio/datetime/table/activityReference/button controls) | Snake-case alias of moduleProperty (moduleProperty takes precedence when both are set). |
| `resource` | string | No | — | — | Name of a declared shared resource this property binds. Alias resourceRef (resource takes precedence). The first general property also binds implicitly when the activity declares resource and sets no explicit control/enum/valuesFrom. |
| `resourceRef` | string | No | — | — | Alias of resource (resource takes precedence when both are set). |
| `resourceType` | string | No | — | — | QName ({namespace}LocalName) of an external BW shared resource this property references. Aliases resource_type and qname (resourceType takes precedence). |
| `resource_type` | string | No | — | — | Snake-case alias of resourceType (resourceType takes precedence when both are set). |
| `qname` | string | No | — | — | Alias of resourceType (resourceType takes precedence when both are set). |
| `control` | string | No | `text`, `password`, `combo`, `checkbox`, `radio`, `spinner`, `file`, `directory`, `datetime`, `table`, `activityReference`, `button` | — | Editor control: activityReference, button, checkbox, combo, datetime, directory, file, password, radio, spinner, table or text. Inferred when omitted (boolean to checkbox, int/integer/short to spinner, enum/valuesFrom to combo, password to password, otherwise text); button is never inferred, is not a model property, renders a push button calling your logic/design handler, and allows only name/label/tooltip/tab/visibleWhen/enabledWhen. |
| `fileExtensions` | array&lt;string> | No | — | `[]` | File-dialog filter patterns for the file control only (for example ["*.json", "*.xml"] or ["*.*"]); rejected on any other control. Defaults to empty. |
| `fileDialogTitle` | string | No | — | `""` (pickers use the property label) | Picker dialog title for file and directory controls; defaults to the property label. Rejected on non-picker controls. |
| `columns` | array&lt;[column](#column)> | No | — | `[]` | Column definitions for the table control; required and non-empty for table, rejected on every other control. |
| `activityFilter` | array&lt;string> | No | — | `[]` (all activities) | Activity type names the activityReference picker accepts; omit or leave empty to accept every activity. Only valid with control activityReference. |
| `enum` | array&lt;string> | No | — | `[]` | Static allowed values for a combo or radio control (string properties only; do not combine with valuesFrom). |
| `options` | array&lt;string> | No | — | `[]` | Alias of enum (enum takes precedence when both are set); static combo/radio values for string properties. |
| `valuesFrom` | [valueSource](#valuesource) | No | — | — | Dynamic combo values from another property of the same activity ({property: &lt;name>}) or from a shared-resource field ({resource: &lt;name>, field: &lt;path>}, field may be a dotted path through nested object fields). Combo controls only; not combined with enum. The loader also accepts a bare property-name string, which the schema does not. |
| `validation` | [validation](#validation) | No | — | — | Bounds for spinner controls ({min, max}); must be a mapping when present. |
| `visibleWhen` | [rule](#rule) | No | — | — | Conditional rule: hide the property's whole row unless the rule matches another property in the same tab. The loader also reads the visible_when, showWhen, show_when and shownWhen spellings; buttons may be targets. |
| `visible_when` | [rule](#rule) | No | — | — | Snake-case alias of visibleWhen. |
| `showWhen` | [rule](#rule) | No | — | — | Alias of visibleWhen (the loader also reads show_when and shownWhen). |
| `shownWhen` | [rule](#rule) | No | — | — | Alias of visibleWhen (the loader also reads showWhen, show_when and visible_when); visibleWhen wins when both are set. |
| `enabledWhen` | [rule](#rule) | No | — | — | Conditional rule: enable/disable the property (recursively) unless the rule matches. Alias enabled_when; buttons may be targets. |
| `enabled_when` | [rule](#rule) | No | — | — | Snake-case alias of enabledWhen. |
| `requiredWhen` | [rule](#rule) | No | — | — | Conditional rule: append " *" to the label while the rule matches. Alias required_when; rejected on buttons, which have no label. |
| `required_when` | [rule](#rule) | No | — | — | Snake-case alias of requiredWhen. |

## field

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Field/element name. Required; an identifier (reserved Java words are rejected for shared-resource fields, which become Java fields/getters, but allowed for activity input/output/fault schema fields). |
| `type` | string | No | `anyuri`, `array`, `bool`, `boolean`, `date`, `datetime`, `decimal`, `double`, `file`, `float`, `int`, `integer`, `long`, `object`, `password`, `short`, `string`, `time` | `string` | Field type: anyuri, array, bool, boolean, date, datetime, decimal, double, file, float, int, integer, long, object, password, short, string, time. Defaults to string; password and file render as xsd:string in activity schemas. The enum key is only supported on string fields. |
| `label` | string | No | — | `name` | Human-readable label shown in the editor. Defaults to the field name. |
| `tooltip` | string | No | — | `""` | Hover text for the field's control. Defaults to empty. |
| `default` | string \| number \| boolean | No | — | `""` | Seed value stored in the model (also the EMF attribute default). Defaults to empty. |
| `optional` | boolean | No | — | `false` | True makes the field optional: minOccurs="0" in activity schemas and a non-required model attribute; for a BW resource-reference field it also selects an OPTIONAL_SINGULAR instead of a MANDATORY_SINGULAR dependency. Defaults to false. |
| `section` | string | No | — | `General` | Form section grouping the field in the shared-resource editor (one generated section class per section). Defaults to General. A field naming a customSections entry is a model attribute only, bound by your hand-written section class. |
| `group` | string \| [group](#group) | No | — | — | Collapsible group inside the section, or a plain string shorthand for {name: &lt;string>}; fields sharing a group name share the group. |
| `control` | string | No | `text`, `password`, `combo`, `checkbox`, `spinner`, `keyvalue`, `file` | — | Editor control: checkbox, combo, file, keyvalue, password, spinner or text. Inferred from type/enum when omitted (boolean to checkbox, integers to spinner, enum strings to a read-only combo, password to a password field, otherwise text); keyvalue edits a JSON object string as a name/value table. |
| `enum` | array&lt;string> | No | — | `[]` | Allowed string values rendered as a read-only combo (string fields only). |
| `moduleProperty` | boolean | No | — | `true` | True wraps the control with BW's module-property chooser. Defaults to true. |
| `module_property` | boolean | No | — | `true` | Snake-case alias of moduleProperty (moduleProperty takes precedence when both are set). |
| `hidden` | boolean | No | — | `false` | True keeps the EMF attribute (saved and loaded) but does not render the field in the UI; hidden fields cannot drive conditional rules. Defaults to false. |
| `placeholder` | string | No | — | `""` | Hint text shown inside an empty text control. Defaults to empty. |
| `readOnly` | boolean | No | — | `false` | True disables the control; the value still binds and is saved. Defaults to false. |
| `priority` | integer | No | — | `0` | Render order within the section: higher values render first and declaration order breaks ties. Defaults to 0. |
| `columns` | array&lt;[column](#column)> | No | — | `[]` | Table column definitions for an array field with nested fields, customizing the generated table's labels, widths and cell editors. |
| `visibleWhen` | [rule](#rule) | No | — | — | Conditional rule: hide this field (and exclude it from the layout) unless the rule matches another field in the same section. The loader also reads the visible_when, showWhen, show_when and shownWhen spellings. |
| `visible_when` | [rule](#rule) | No | — | — | Snake-case alias of visibleWhen. |
| `shownWhen` | [rule](#rule) | No | — | — | Alias of visibleWhen (the loader also reads showWhen, show_when and visible_when); visibleWhen wins when both are set. |
| `enabledWhen` | [rule](#rule) | No | — | — | Conditional rule: keep the field visible but enable/disable it (recursively) unless the rule matches. Alias enabled_when. |
| `enabled_when` | [rule](#rule) | No | — | — | Snake-case alias of enabledWhen. |
| `requiredWhen` | [rule](#rule) | No | — | — | Conditional rule: append " *" to the label while the rule matches (the field's own optional setting is unchanged). Alias required_when. |
| `required_when` | [rule](#rule) | No | — | — | Snake-case alias of requiredWhen. |
| `validation` | [validation](#validation) | No | — | — | Validation/bounds: min/max set spinner bounds for integer fields; regex is checked live on text fields and message is shown as the tooltip on mismatch. |
| `valueMap` | [valueMap](#valuemap) | No | — | — | Listen to another field and write the mapped value into this field and its model attribute. |
| `resourceType` | string | No | — | — | QName ({namespace}LocalName) of an external BW shared resource shown with the native BW resource picker. Requires resourceFileExtension. Aliases resource_type and qname (resourceType takes precedence). |
| `resource_type` | string | No | — | — | Snake-case alias of resourceType (resourceType takes precedence when both are set). |
| `qname` | string | No | — | — | Alias of resourceType (resourceType takes precedence when both are set). |
| `resourceFileExtension` | string | No | — | — | Native file extension the BW resource picker filters on (for example sslClientResource), declared explicitly rather than guessed from the QName. Required when resourceType is set; may not be set on its own. |
| `resourceViewer` | string | No | `resource`, `identity` | `resource` | BW resource viewer: identity (identity-reference viewer) or resource (default, named-resource viewer). |
| `itemName` | string | No | — | — | For an array field, the name of the repeating item element (the generated container holds a repeating child with this name). Must be an identifier. |
| `itemType` | string | No | `anyuri`, `bool`, `boolean`, `date`, `datetime`, `decimal`, `double`, `file`, `float`, `int`, `integer`, `long`, `password`, `short`, `string`, `time` | `string` | Scalar item type for an array field without nested fields (array and object are not allowed here, and it cannot be combined with nested fields). Defaults to string. Allowed: anyuri, bool, boolean, date, datetime, decimal, double, file, float, int, integer, long, password, short, string, time. |
| `fields` | array&lt;[field](#field)> | No | — | `[]` | Child fields for object or array fields (recursive field objects). |

## column

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | — | — | Column name; becomes an attribute of the generated row class. Required and unique per table (also ignoring the case of the first letter). |
| `label` | string | No | — | `""` (derived from name) | Column heading label. Defaults to empty, in which case the generated table falls back to a label derived from name. |
| `type` | string | No | `string`, `password`, `int`, `integer`, `long`, `short`, `boolean`, `bool`, `double`, `float`, `decimal` | `string` | Column value type: bool/boolean, decimal, double, float, int/integer, long, password, short or string. Defaults to string and picks the cell editor (boolean columns get a checkbox editor). |
| `width` | integer | No | >= 20 | omitted (default width) | Column width in pixels. Omit for the default column width; when set it must be a positive integer (schema minimum 20). |
| `editor` | string | No | `text`, `checkbox` | omitted (inferred from type) | Cell editor: text or checkbox. Defaults to empty, inferred from type (checkbox for boolean columns, otherwise text). |

## rule

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `field` | string | Yes* | — | — | Name of the controlling field or property in the same section/tab. Exactly one of field or name is required. |
| `name` | string | Yes* | — | — | Alias of field (field takes precedence when both are set). Exactly one of field or name is required. |
| `equals` | string \| number \| boolean | No | — | — | Match when the controlling value equals this scalar (compared as text; against a boolean controller it must be "true" or "false"). |
| `notEquals` | string \| number \| boolean | No | — | — | Match when the controlling value does not equal this scalar. Alias not_equals. |
| `not_equals` | string \| number \| boolean | No | — | — | Snake-case alias of notEquals. |
| `in` | array&lt;string \| number \| boolean> | No | — | — | Match when the controlling value is one of these scalars. |
| `inValues` | array&lt;string \| number \| boolean> | No | — | — | Alias of in. |
| `values` | array&lt;string \| number \| boolean> | No | — | — | Alias of in. |

* Conditionally required: one of the anyOf/oneOf groups named in this section's descriptions must be present.

## validation

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `regex` | string | No | — | — | Regular expression checked live against text values; when the value does not match, message is shown as the tooltip. |
| `message` | string | No | — | — | Tooltip text shown when regex does not match the value. |
| `min` | integer \| string | No | — | — | Minimum value; sets the spinner lower bound for integer controls. |
| `max` | integer \| string | No | — | — | Maximum value; sets the spinner upper bound for integer controls. |

## group

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | No | — | — | Group identifier; fields with the same group name share one collapsible section. A plain string group value is shorthand for {name: &lt;string>}. |
| `label` | string | No | — | `name` | Group heading label. Defaults to name. |
| `collapsed` | boolean | No | — | `false` | True starts the group collapsed. Defaults to false. |

## valueMap

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `field` | string | No | — | — | Name of the field listened to; its current value selects the mapped value written into this field. |
| `values` | object&lt;string, string \| number \| boolean> | No | — | — | Mapping from source-field values to the values written into this field and its model attribute (for example {HTTP: 80, HTTPS: 443}). |

## valueSource

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `property` | string | Yes* | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Another property of the same activity whose value supplies the combo values. Exactly one form is used: property, or resource + field. |
| `resource` | string | Yes* | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Shared resource declared under sharedResources whose field supplies the combo values; must be paired with field and must not be an abstract shared resource for a concrete activity. |
| `field` | string | Yes* | `^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$` | — | Field path on resource: dot-separated identifiers descending through nested object fields (flattened to the EMF attribute). Must be paired with resource. |

* Conditionally required: one of the anyOf/oneOf groups named in this section's descriptions must be present.

## schemaRef

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `file` | string | Yes | non-empty (>= 1 characters) | — | XSD or WSDL file holding the imported schema, relative to palette.yaml (an absolute path is kept as-is); must exist when the descriptor loads. Required and non-empty. |
| `element` | string | Yes* | non-empty (>= 1 characters) | — | Global element name whose complex type becomes the field list (in an XSD, or a WSDL's inline types schemas). Exactly one of element or message is required. |
| `message` | string | Yes* | non-empty (>= 1 characters) | — | WSDL message name whose single element-typed part names the root element; type-typed or multi-part messages are rejected, and message on an XSD file is rejected. Exactly one of element or message is required. |

* Conditionally required: one of the anyOf/oneOf groups named in this section's descriptions must be present.

## customTab

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Tab name: a Java identifier, unique per activity (case-insensitively); General, Advanced, Input and Output are reserved. The hand-written section class is &lt;Activity>&lt;Name>Section under logic/design/. |
| `label` | string | No | — | `name` | Tab label shown in the editor. Defaults to name. |

## sharedResource

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Shared-resource type name that activities reference with resource: &lt;name>. Must be an identifier, unique in the palette, and not a reserved Java word (case-insensitively). |
| `abstract` | boolean | No | — | `false` | True marks a template-only entry: validated at load but never generated. Defaults to false. |
| `extends` | string | No | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Name of a single parent shared resource in the same palette to inherit from (single inheritance; chains work). Fields and customSections merge by entry name; unset scalar keys are inherited. |
| `displayName` | string | No | — | `name` | Editor title/label for the shared resource. Defaults to name. |
| `display_name` | string | No | — | — | Snake-case alias of displayName (displayName wins when both are set). |
| `icon` | string | No | — | — | PNG path (relative to palette.yaml or absolute) replacing the generated placeholder shared-resource icons (the 16/48 design slots); must exist, have a PNG signature and be at most 1 MiB. |
| `customSections` | array&lt;[customSection](#customsection)> | No | — | `[]` | Extra hand-written form sections (see customSection). Fields naming a custom section are model attributes only, bound by your hand-written section class under logic/design/. |
| `testConnection` | boolean \| [testConnection](#testconnection) | No | — | `false` | Design-time Test Connection button in the shared-resource editor: true, false (the default when absent), or {label: &lt;button text>} (a testConnection object). Requires at least one field; clicking runs your logic/design/&lt;Resource>ConnectionTester off the UI thread. |
| `fields` | array&lt;[field](#field)> | No | — | `[]` | Resource fields driving the EMF model, the runtime getters and the generated design UI. |

## customSection

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `name` | string | Yes | `^[A-Za-z_][A-Za-z0-9_]*$` | — | Section name: a Java identifier, unique per shared resource (case-insensitively); General is reserved (the generated main section). The hand-written class is &lt;Resource>&lt;Name>Section under logic/design/; a name whose class would also be generated (main, scalar, table or test-connection) is rejected as a clash. |
| `label` | string | No | — | `name` | Section header label. Defaults to name. |

## testConnection

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `label` | string | No | — | `Test Connection` | Test Connection button text (also the section header). Defaults to "Test Connection"; must be non-empty when set, and label is the only allowed key. |

## ref entry

| Key | Type | Required | Allowed values | Default | Description |
|---|---|---|---|---|---|
| `ref` | string | Yes | — | — | Path (relative to palette.yaml, or absolute) to a YAML file holding one activity or shared-resource entry; the file's mapping replaces this entry (a wrapping activity/sharedResource key is unwrapped). |
