# Descriptor guide

`palette.yaml` is the single source of truth for a palette: its identity,
activities, properties, schemas, shared resources and optional demo application.
PaletteKit generates the Eclipse projects, XSDs, Java scaffolds and p2 repository
from it.

Every descriptor has this shape:

```yaml
schemaVersion: 1        # optional; 1 is the only supported version
palette: ...            # required - identity of the plugin
activities: ...         # required - at least one
sharedResources: ...    # optional
demo: ...               # optional sample application
documentation: ...      # optional; may also live under palette.documentation
```

Entries in `activities` and `sharedResources` can be inlined or loaded from
another file with `ref:`.

A generated JSON Schema describes the same vocabulary:

```bash
palettekit schema                # print the schema
palettekit schema -o palette.schema.json
```

Use it for editor autocomplete and validation (for example the VS Code YAML
extension); the designer serves it at `/api/schema` and MCP clients can read it
too. For every key - type, required, allowed values, default and description -
see the generated [descriptor key reference](DESCRIPTOR-REFERENCE.md). This page
is the prose guide.

## `schemaVersion` and `ref:` entries

`schemaVersion` is optional and defaults to `1`. Only version `1` is supported
(`1`, `"1"` and `"1.0"` load); any other value fails loading.

A `ref:` entry loads one activity or shared resource from another YAML file:

```yaml
schemaVersion: 1
palette: { name: RefTools, package: com.acme.bw.reftools }
activities:
  - ref: ./activities/fetch.yaml    # the file holds the Fetch activity entry
```

The entry may contain only `ref`. The path is relative to `palette.yaml` (an
absolute path is kept as-is), and the referenced file holds a single entry
mapping, optionally wrapped in `activity:` or `sharedResource:`. The file
replaces the entry entirely - sibling keys next to `ref:` are not merged in.

A few historical alias spellings are still accepted - for example
`shared_resources` for `sharedResources`, `options` for `enum`, `resourceRef`
for `resource`, `display_name` for `displayName` and `visible_when` / `showWhen`
for `visibleWhen`. The canonical camelCase spelling wins when both are set, and
the key reference lists every alias next to its key.

## `palette`

| Key | Used for |
|---|---|
| `name` | required; palette identifier, activity IDs (`bw.<name>.<activity>`), bundle and Java names |
| `package` | required; Java package and Eclipse bundle prefix |
| `displayName` | Studio drawer label (defaults to `name`) |
| `namespace` | EMF package URI and base of each activity schema namespace |
| `version` | base bundle version; a build timestamp qualifier is appended |
| `provider` | vendor in bundle/feature metadata and Studio |
| `icon` | optional PNG shown in the Studio drawer (see [Icons](#icons)) |
| `documentation` | overview text and links for the generated user guide |

```yaml
palette:
  name: DemoTools
  package: com.acme.bw.demotools
  displayName: Demo Tools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.2.0
  provider: ACME Corp
  icon: icons/palette.png
```

### Palette documentation

`documentation` holds text used only by the generated HTML user guide
(`palettekit docs`, and the `doc/` folder `build` writes into the palette
distribution). It may sit under `palette:` or at the top level; if both are
given they are merged (the nested `overview` wins, links are combined without
duplicates).

```yaml
documentation:
  overview: What this palette does, in a paragraph or two.
  links:
    - { label: Project site, url: https://example.com/palette }
```

`overview` is a string and `links` is a list of `{label, url}` mappings whose
URLs must be `http`/`https` with a host; anything else fails loading. `generate`
and `build` also wrap the guide in an Eclipse help bundle with a TOC and
context help for every activity and shared resource.

### Icons

`palette.icon`, an activity's `icon` and a shared resource's `icon` name a PNG
relative to `palette.yaml` (absolute paths are kept as-is):

```yaml
palette: { icon: icons/palette.png }
activities:
  - { name: PriceOrder, icon: icons/price-order.png }
sharedResources:
  - { name: ApiConnection, icon: icons/api-connection.png }
```

The file is checked at load: it must exist, be a non-empty PNG of at most
1 MiB (SVG is rejected). Any size is scaled to the 16/32/48 variants, keeping
the aspect ratio on a transparent square; a 32x32 PNG with transparency is
recommended. Scaling uses Pillow when installed; without it, a built-in scaler
handles common non-interlaced PNGs. Omit `icon` for the generated placeholder
initial-letter icons.

## `demo`

| Key | Used for |
|---|---|
| `appDir` | folder with the sample BW application and `.application` project; `build` copies it to `demo/bw-app/` and `palettekit test` reads its `.bwt` tests |

```yaml
demo:
  appDir: bwapp
```

`palettekit test --generate-demo` can create a demo application when no
`appDir` exists: it drives BW's headless designer to create the module,
application and process with the palette activity, then validates (and
optionally exports) it. It needs BW/Studio and an installed palette, and creates
no `.bwt` tests.

## `sharedResources[]`

Shared resources are reusable configuration objects (connections, credentials,
timeouts) that activities bind to. Multiple resources are supported; each
generates model, design and runtime bundles packaged as a design feature and a
model feature.

```yaml
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "http://localhost:8080" }
      - { name: apiKey, type: password, label: API key, optional: true }
      - { name: timeout, type: int, default: "30000", optional: true }
```

`name` is the type activities reference with `resource: ApiConnection`;
`displayName` is the editor title; `fields` drive both the EMF model and the
generated Studio form. Each shared resource generates model, design and runtime
bundles, packaged as a design feature (design bundle) and a model feature (model
and runtime bundles). The optional `icon` PNG (see [Icons](#icons)) replaces the
shared resource's 16/48 design icons. A shared resource may also declare
`abstract: true` and/or `extends: <Name>` (see [Inheritance](#inheritance)).

The generated shared-resource bundles declare the
`com.tibco.bw.sharedresource.model` capability (named `bw.<resource>`), and
Studio adds the matching `Require-Capability` to the module manifest when the
resource is used. A module project assembled by hand - not by Studio - must add
that `Require-Capability` line itself.

### Shared-resource field keys

Every field needs a `name`; `type` defaults to `string` and accepts `string`,
`password`, `int`, `long`, `short`, `boolean`, `float`, `double`, `decimal`,
`object`, `array` and `file`. `label` defaults to the humanized name;
`tooltip` is hover text; `default` seeds the value; `optional: true` marks it
non-required.

- **Layout:** `section` groups fields (default `General`); `priority` renders
  higher first within a section and declaration order breaks ties; `group`
  wraps fields in a collapsible group; `columns` customizes the table generated
  for an `array` with nested `fields` (`name`, `label`, `width`, optional
  `editor: text|checkbox`).
- **Controls:** the type normally picks the widget - boolean to checkbox,
  integers to spinner, `enum` to combo, password to password, text to text.
  `control` overrides it with `text`, `password`, `combo`, `checkbox`,
  `spinner`, `keyvalue` (name/value JSON editor) or `file` (browse button).
  `enum` lists fixed combo values; `placeholder` sets empty-field hint text;
  `moduleProperty` (default `true`) wraps editable scalar controls with BW's
  module-property chooser.
- **Conditional rules:** `visibleWhen` hides the field, `enabledWhen`
  enables/disables it and `requiredWhen` appends ` *` to its label. Rules
  re-evaluate when the controller changes, must reference another visible field
  in the same section, and only a boolean, text or combo/enum field can drive
  them. `equals`, `notEquals`/`not_equals` and `in`/`inValues`/`values` are the
  rule forms.
- **Validation and state:** integer `validation.min`/`max` bound the spinner;
  text `validation.regex` with `message` checks live and shows the message as a
  tooltip on mismatch. The regex is a Java pattern matched anywhere in the
  value (`java.util.regex.Matcher.find`), so anchor with `^`/`$` as needed.
  `readOnly` disables editing but still saves the value;
  `hidden` keeps the model attribute without rendering a control.
- **Value maps:** `valueMap: {field: scheme, values: {HTTP: 8080, HTTPS: 443}}`
  writes the mapped value into this field and its model when the controller
  changes.
- **Native BW resources:** `resourceType` (a QName `{namespace}LocalName`) plus
  `resourceFileExtension` show BW's native resource picker; `resourceViewer` is
  `resource` (default) or `identity` for an Identity Provider. At runtime the
  getter returns BW's `ResourceReference` (or `null` when unbound).
  `optional: true` makes the BW dependency optional instead of mandatory.
- **Custom sections:** `customSections` declares `{name, label}` sections whose
  UI you hand-write in `logic/design/<Resource><Section>Section.java`. Fields
  naming a custom section are model attributes only (no generated control), so
  conditional rules around them are rejected at load time.
- **Test connection:** `testConnection: true` (or `{label: "..."}`) adds a
  Test Connection button and generates
  `logic/design/<Resource>ConnectionTester.java`, whose `TestResult test(...)`
  method runs off the UI thread and is compiled into the design bundle only.
  The resource must declare at least one field.

```yaml
sharedResources:
  - name: ApiConnection
    testConnection: true
    customSections:
      - { name: Diagnostics, label: Diagnostics }
    fields:
      - { name: baseUrl, type: string, label: Base URL, default: "http://localhost:8080" }
      - { name: mode, type: string, label: Mode, enum: [NONE, TOKEN], default: NONE, section: Authentication }
      - name: token
        type: password
        label: Token
        optional: true
        section: Authentication
        visibleWhen: { field: mode, equals: TOKEN }
        requiredWhen: { field: mode, equals: TOKEN }
      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }
```

Generated custom-section and tester files are created once and never
overwritten. For every key, allowed values and defaults, see the
[sharedResource](DESCRIPTOR-REFERENCE.md#sharedresource) and
[field](DESCRIPTOR-REFERENCE.md#field) tables in the key reference. The
ui-showcase example exercises a custom shared-resource section and the
test-connection button in real Studio (see the [support matrix](support-matrix.md)).

## Inheritance

An activity or shared resource can declare `abstract: true` and/or
`extends: <Name>` to share common definitions:

```yaml
sharedResources:
  - name: BaseConnection
    abstract: true
    fields:
      - { name: host, type: string, default: localhost }
      - { name: port, type: int, default: "8080" }
  - name: ApiConnection
    extends: BaseConnection
    fields:
      - { name: port, type: int, default: "8443" }
      - { name: apiKey, type: password, optional: true }

activities:
  - name: BaseCall
    abstract: true
    kind: sync
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com" }
    fault:
      - { name: errorCode, type: string, optional: true }
  - name: FetchOrder
    extends: BaseCall
    input:
      - { name: orderId, type: string }
```

- `abstract: true` marks a template: it is validated at load time but never
  generated (no bundles, palette entries, logic stubs or docs pages). A palette
  whose activities are all abstract fails loading.
- `extends: <Name>` inherits from another entry of the **same kind** in the same
  palette. Chains such as A <- B <- C work; multiple inheritance, cross-kind
  parents, unknown parents and cycles are rejected. Resolution happens at load
  time before the rest of validation, so validation, `plan`, docs, generation
  and tests all see resolved entries and never abstract ones.
- Merge rules: `name` is always the child's own. Scalar keys the child omits are
  inherited and child values override them. `properties`, `input`, `output`,
  `fault`, `fields`, `customTabs` and `customSections` merge by entry `name`: a
  child override replaces the parent's entry in place, then child additions
  follow in declaration order.
- A child's effective `kind` must equal its parent's (aliases normalize to
  `signalin`; an omitted kind defaults to `sync`). A concrete activity cannot
  bind directly to an abstract shared resource - bind its concrete child.
- `palettekit validate` reports how many concrete entries came from
  inheritance, `palettekit plan` shows `extends=<parent>`, and the designer
  keeps `abstract`/`extends` in the YAML on save.

## `activities[]`

Each activity in the list is registered in the palette's one design bundle, with its own Java package; all activities share the palette's one model bundle and one runtime bundle.

| Key | Used for |
|---|---|
| `name` | required; activity type name, class names and schema element names |
| `abstract` / `extends` | template flag / single parent name (see [Inheritance](#inheritance)) |
| `description` | palette tooltip |
| `documentation` | longer description on the activity's generated-docs page |
| `icon` | PNG shown on the process canvas and palette (see [Icons](#icons)) |
| `kind` | `sync` (default), `async`, `starter` or `signalin` |
| `schema` | `inline` (default) or `dynamic` |
| `resource` | shared resource name declared in `sharedResources` |
| `runtimeTemplate` | override the generated runtime class: a template directory or `sync`/`async`/`starter`/`signalin` |
| `property` / `properties` | General and Advanced tab properties |
| `customTabs` | hand-written extra property tabs: `{name, label}` entries |
| `input` / `output` / `fault` | inline schema field lists |
| `inputSchema` / `outputSchema` / `faultSchema` | import fields from an XSD/WSDL file |

```yaml
activities:
  - name: PriceOrder
    description: Prices an order.
    kind: sync
    schema: inline
    resource: ApiConnection
```

`name` is the activity type (`bw.demotools.priceorder`) and the prefix of every
generated class and XSD element. `documentation` is a string shown only in the
generated HTML user guide.

### Kinds

| Kind | Generated runtime | Behaviour |
|---|---|---|
| `sync` | typed base + user-owned `<Activity>SynchronousActivity` with `execute(input)` | receives input, returns output; exceptions become faults |
| `async` | user-owned `<Activity>AsynchronousActivity` skeleton | starts work and resumes the process through a callback |
| `starter` | user-owned `<Activity>EventSource` with `emit(...)` | starts a process for every event; no input and no fault channel |
| `signalin` | event-source runtime with `emit(...)` | a running process pauses at the activity and resumes on a matching signal; aliases `signal-in` and `signal_in` |

`sync` and `async` bases expose `processContext()` inside engine execution.
See [Writing activity logic](ACTIVITY-LOGIC.md) for the lifecycle and the
[support matrix](support-matrix.md) for what has been verified in Studio.

### Schema mode

- `inline`: the `input`/`output`/`fault` lists are the fixed schema; no
  Input/Output Editor tabs are generated.
- `dynamic`: the designer picks the root elements in Studio's Input/Output
  Editor tabs, and the selection is stored in the activity model as a QName.
  The selection is design-time only: your runtime code must read
  `activityConfig.getInputElementQName()` / `getOutputElementQName()` and
  honour it (see [Dynamic schema activities](ACTIVITY-LOGIC.md#dynamic-schema-activities)).

### Properties

```yaml
activities:
  - name: PriceOrder
    property: { name: taxRate, label: Tax Rate (%), default: "8.25" }
    properties:
      - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
      - { name: legacyMode, label: Legacy mode, type: boolean, moduleProperty: false }
      - { name: retryCount, label: Retry Count, type: int, default: "3",
          validation: { min: 0, max: 10 }, tab: advanced }
      - { name: mode, label: Mode, enum: [Fast, Safe] }
      - { name: connection, type: resourceref, resource: ApiConnection }
```

`property` is one field; `properties` is a list. `tab: advanced` places the
property in the generated Advanced tab, which is created only when at least one
property uses it. `tab: <name>` naming a declared custom tab makes the property
model-only (see [Custom tabs](#custom-tabs)); any other tab value is rejected.

`type` is `string` (default), `password`, `int`/`integer`, `long`, `short`,
`boolean`/`bool`, `double`, `float`, `decimal`, or a shared-resource reference
(`resourceref`, `resource`, `sharedresource`). `control` may override the
inferred widget:

| Control | Widget | Type | `moduleProperty` |
|---|---|---|---|
| `text` | text box | any scalar | yes (default) |
| `password` | password field | `password`, `string` | yes |
| `combo` | read-only combo (`enum`/`valuesFrom`) | `string` | yes |
| `checkbox` | check box | `boolean` | yes |
| `radio` | radio group over `enum` | `string` | no; `true` renders a combo instead |
| `spinner` | spinner (`validation.min`/`max`) | `int`/`integer`/`short` | yes |
| `file` | file picker | `string` | yes |
| `directory` | directory picker | `string` | yes |
| `datetime` | date/time picker | `string` (ISO `yyyy-MM-dd'T'HH:mm:ss`) | no; `true` is rejected |
| `table` | editable table of typed rows (`columns`) | `string` | no; `true` is rejected |
| `activityReference` | activity picker (`activityFilter`) | `string` | no; `true` is rejected |
| `button` | push button calling your handler (see [Button](#button)) | none | any `moduleProperty` key is rejected |

- Without `control`, boolean becomes checkbox, integers become spinner,
  `enum`/`valuesFrom` become combo, password becomes password, and other
  scalars become text (`long` is text because the SWT spinner cannot hold it).
  `button` is never inferred.
- Spinner and checkbox values are stored as strings in the model. `file` and
  `directory` use BW's native pickers; `fileExtensions` (file only) sets the
  filter patterns and `fileDialogTitle` (both) sets the dialog title.
- `table` requires `columns` (`name` required, plus optional `label`, `type`,
  `width` and `editor: text|checkbox`). Rows are stored as typed model objects,
  so logic reads them through typed getters instead of parsing strings.
- `activityReference` stores the chosen activity's name; `activityFilter`
  optionally restricts the picker by activity type name.
- `valuesFrom` fills a combo from another property or shared-resource field:
  `valuesFrom: {property: operations}` or
  `valuesFrom: {resource: GraphQLClient, field: operations}`. A dotted `field`
  path resolves through flattened nested object fields; string values split on
  commas, semicolons and newlines. The controller must be declared in the same
  activity (or resource), and the combo refreshes when the selection changes.
- `visibleWhen`, `enabledWhen` and `requiredWhen` work on properties like on
  shared-resource fields, within the same tab (`general` and `advanced` never
  cross). The controller must be a boolean, text or combo/enum property;
  `datetime`, `table`, `activityReference`, button and resource-reference
  properties cannot drive a rule. The [property key reference](DESCRIPTOR-REFERENCE.md#property)
  lists the remaining keys (`validation`, `moduleProperty`, `fileExtensions`,
  ...) with their defaults.

#### Button

A `button` property renders a push button that runs your design-time handler:

```yaml
- name: testConnection
  label: Test Connection
  control: button
  tooltip: Checks the endpoint now.
  visibleWhen: { field: useExtras, equals: true }
```

Only `name`, `label`, `tooltip`, `tab` (`general` default or `advanced`),
`visibleWhen` and `enabledWhen` are allowed on a button; `requiredWhen`, any
value key and custom tabs are rejected. A button has no model value. Generation
creates `logic/design/<Activity><PropertyCap>ButtonHandler.java` once with the
contract:

```java
public void onClick(org.eclipse.swt.widgets.Shell shell, PriceOrder model) { ... }
```

The handler runs on the UI thread inside a transactional command (so plain
model setters are undoable and mark the process dirty) and is compiled into the
design bundle. `plan` lists it; the ui-showcase example verifies in Studio that
the button renders and its dialog opens.

### Custom tabs

`customTabs` declares extra property tabs whose UI you write:

```yaml
activities:
  - name: FetchReport
    customTabs:
      - { name: Diagnostics, label: Diagnostics }
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com/reports" }
      - { name: debugLevel, label: Debug Level, default: INFO, tab: Diagnostics }
```

`name` is a unique Java identifier; `General`, `Advanced`, `Input` and `Output`
are reserved. Properties using a custom tab are model attributes only, with no
generated control and no conditional rules (implement rules in your section).
Generation creates `logic/design/<Activity><TabName>Section.java` once, a
compiling skeleton extending `AbstractBWTransactionalSection`, and registers the
tab in the design `plugin.xml` after the generated tabs. `plan` lists it; the
custom-tab example verifies the tab renders and edits round-trip in Studio.

### Schema fields

The `input`, `output` and `fault` lists share one field grammar:

```yaml
activities:
  - name: PriceOrder
    input:
      - { name: orderId, type: string }
      - name: customer
        type: object
        fields:
          - { name: customerId, type: string }
          - { name: segment, type: string, enum: [GOLD, SILVER, BRONZE] }
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
      - { name: tags, type: array, itemType: string }
      - { name: discountCode, type: string, optional: true }
    output:
      - { name: total, type: decimal }
    fault:
      - { name: reason, type: string }
```

| Field key | Used for |
|---|---|
| `name` | element name (required) |
| `type` | `string` (default), `password`, `int`/`integer`, `long`, `short`, `boolean`/`bool`, `decimal`, `double`, `float`, `date`, `datetime`, `time`, `anyuri`, `object`, `array` or `file` |
| `optional` | `minOccurs="0"` |
| `enum` | inline string enumeration (`string` fields only) |
| `itemName` / `itemType` | array item element name / scalar item type |
| `fields` | child fields for `object` or `array` |

Each non-empty list generates a `PriceOrderInput`, `PriceOrderOutput` or
`PriceOrderFault` global element in `<namespace>/PriceOrder`: `object` becomes
an inline `complexType/sequence`, `array` a container with a repeating
`itemName` child, `enum` an inline `simpleType/restriction`, and `optional`
`minOccurs="0"`. `password` and `file` render as `xsd:string`. For `sync`
activities the same fields become the typed `Input`/`Output` Java classes used
by `execute()`; an exception you throw becomes a fault carrying its message.

### Importing XSD / WSDL

Instead of inline lists, an activity can import fields from a local schema:

```yaml
activities:
  - name: GetOrder
    inputSchema: { file: schemas/orders.xsd, element: OrderRequest }
    outputSchema: { file: schemas/orders.xsd, element: OrderResponse }
    faultSchema: { file: schemas/orders.xsd, element: OrderFault }
  - name: LookupOrder
    inputSchema: { file: schemas/service.wsdl, message: GetOrder }
    outputSchema: { file: schemas/service.wsdl, element: GetOrderResponse }
```

- `file` is required and relative to `palette.yaml`. Give exactly one of
  `element` (global element) or `message` (WSDL message whose single element
  part names the root element; `message` on XSD is rejected).
- Each `*Schema` key is mutually exclusive with the matching inline list.
- The schema converts to the inline field model at load time, so validation,
  planning, generation and typed beans behave as if written inline. The designer
  keeps the `*Schema` key untouched on save; edit the schema file to change it.
- Supported constructs include sequences/all, nested and global elements,
  optional/repeating elements, scalar types, string enumerations and local
  includes/imports. Attributes, `xs:choice`, `xs:any`, substitution groups,
  mixed content, recursion, derivation, groups, repeating particles and
  non-string enums fail loading with a named error. Remote schemas are not
  fetched. See the [support matrix](support-matrix.md#key-limitations) for the
  full list.

## Current limits

- Conditional rules work only within one section or tab; a `datetime` rule
  target always shows a concrete date/time even when its model value is empty.
- Dynamic schema selections are design-time only; the runtime must read them.
- File/directory picker, datetime, table, activity-reference and button widgets,
  custom tabs, custom sections and the test-connection button are generated and
  verified rendering in Studio; typed-table cell edits persist across save and
  reopen. Runtime table-row persistence in the engine is not verified.
- `valuesFrom` lists scalars or collections of scalars (objects render as
  `toString`) and refreshes when the watched property or the selected shared
  resource changes; it does not live-refresh while the shared resource's own
  editor is open.

The [support matrix](support-matrix.md) is the authoritative list of platform,
engine, packaging, schema-import and Studio validation limits; anything not
listed there as supported is not supported.
