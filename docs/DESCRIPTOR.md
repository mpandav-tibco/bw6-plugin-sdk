# Descriptor reference

`palette.yaml` is the single source of truth for a palette: activities, their properties and schemas, shared resources and the optional demo application all come from one document.

A machine-readable JSON Schema of this vocabulary is available:

```bash
palettekit schema            # print the schema
palettekit schema -o palette.schema.json
```

Editors can use it for YAML autocomplete and validation (for example with the VS Code YAML extension), the designer UI serves it at `/api/schema`, and MCP clients can read the same schema to describe the available keys.

```yaml
palette:
  name: DemoTools
  displayName: Demo Tools
  package: com.acme.bw.demotools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.0.0
  provider: ACME Corp

demo:
  appDir: bwapp        # optional sample BusinessWorks application

activities:
  - name: PriceOrder
    ...
```

Top-level keys are `palette` (required), `activities` (required, at least one), `sharedResources`, `demo` and `schemaVersion`. `schemaVersion: 1` is the only supported version and may be omitted. Entries in `activities` and `sharedResources` can be inlined or loaded from another file with `ref: ./path/to/entry.yaml`.

## `palette`

| Key | Required | Used for |
|---|---|---|
| `name` | yes | palette IDs, class prefixes, `bw.<name>` activity IDs |
| `package` | yes | Java package and Eclipse bundle IDs |
| `displayName` | no | label in the Studio palette drawer |
| `namespace` | no | EMF package URI and activity schema namespace (defaults to `http://ns.example.com/bw/palette/<name>`) |
| `version` | no | base version (a build timestamp is appended as the qualifier) |
| `provider` | no | bundle/feature vendor |

## `demo`

| Key | Used for |
|---|---|
| `appDir` | folder with the sample BW application and `.application` project; `palettekit test` reads its `.bwt` tests |

## `sharedResources[]`

Optional shared resources that activities can bind to. Multiple resources are supported; each generates its own model/design/runtime feature set.

```yaml
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string }
      - { name: apiKey, type: string }
      - { name: timeout, type: int, optional: true }
```

### Shared-resource field UI keys

Fields drive both the EMF model and the generated design UI. Supported keys:

| Key | Meaning |
|---|---|
| `name`, `type`, `label`, `tooltip`, `default`, `optional` | model attribute and basic UI |
| `section` | UI section (group) the field belongs to |
| `control` | `text`, `password`, `combo`, `checkbox`, `spinner`, `keyvalue` or `file` (auto when omitted) |
| `enum` | inline string enumeration; renders a read-only combo |
| `hidden` | keep the EMF attribute but do not render it in the UI |
| `placeholder` | hint text shown in an empty text/password control |
| `visibleWhen` | `{ field, equals, not_equals, in_values }` - show/hide the field |
| `enabledWhen` | same grammar - keep the field visible but enable/disable it |
| `requiredWhen` | same grammar - append ` *` to the label while the rule is true |
| `readOnly` | disable the control; the value still binds and is saved |
| `validation` | `{ regex, message, min, max }` - regex tooltip on text, spinner bounds on int |
| `priority` | integer; higher renders first within a section (declaration order breaks ties) |
| `columns` | for array fields: `[{ name, label, width, editor: text\|checkbox }]` |
| `group` | `{ name, label, collapsed }` - collapsible group inside the section |
| `valueMap` | `{ field, values: { ... } }` - set this field's value from another field |
| `resourceType`, `resourceFileExtension`, `resourceViewer` | native BW shared-resource reference (`resource` or `identity` viewer) |
| `moduleProperty` | `false` for plain (non-module-property) controls |

Rules (`visibleWhen`, `enabledWhen`, `requiredWhen`) share one grammar and re-evaluate when the controlling field changes. `notEquals`/`not_equals`, `in`/`inValues`/`values` and `showWhen` are accepted aliases.

## `activities[]`

Each activity in the list is generated as its own bundle set and merged into the palette.

| Key | Required | Used for |
|---|---|---|
| `name` | yes | activity type name (`PriceOrder`), classes and schema element names |
| `description` | no | palette tooltip |
| `kind` | no | `sync` (default), `async` or `starter` (event source) |
| `schema` | no | `inline` (default) or `dynamic` (Input/Output Editor) |
| `resource` | no | shared resource name declared in `sharedResources`; valid for every kind |
| `runtimeTemplate` | no | override the generated runtime class (your own code goes in `logic/`, see [Writing activity logic](ACTIVITY-LOGIC.md)); built-in variant name such as `graphql-query`, or a template directory (built-in variant name such as `graphql-query`, or a template directory) |
| `property` / `properties` | no | activity properties shown in the General and Advanced tabs |
| `input` | no | input schema fields |
| `output` | no | output schema fields |
| `fault` | no | fault schema fields |

### `property`

```yaml
property:
  name: taxRate
  label: Tax Rate (%)
  type: string
  default: "8.25"
  tooltip: Sales tax percentage applied to the discounted subtotal.
```

`name` drives the EMF attribute (`TaxRate`), `label` the UI label and `default` the value used when the activity is created. `property` creates one field; use `properties` for a list:

```yaml
properties:
  - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
  - { name: retryCount, label: Retry Count, default: "3", tab: advanced }
```

Properties accept `string`, `password`, `int`/`integer`, `long`, `short`, `boolean`/`bool`, `double`, `float`, `decimal`, or a resource reference (`resourceref`, `resource`, `sharedresource`). `tab: advanced` places the field in the generated Advanced section. `control` can be `text`, `password`, `combo`, `checkbox` or `radio`; `enum`/`options` supply combo/radio values. `visibleWhen` is accepted on properties, but conditional rules are currently generated for shared-resource fields only.

### Schema fields

`input`, `output` and `fault` are lists of fields. A field is:

```yaml
- name: items            # element name
  type: array            # string | int | long | boolean | decimal | date | object | array | ...
  itemName: item         # array item element name
  optional: true         # minOccurs=0
  enum: [A, B]           # inline string enumeration
  fields:                # children for object/array
    - { name: sku, type: string }
```

Supported field types are `string`, `password`, `int`/`integer`, `long`, `short`, `boolean`/`bool`, `decimal`, `double`, `float`, `date`, `datetime`, `time`, `anyuri`, `object`, `array` and `file`. `password` and `file` render as `xsd:string`.

The generator turns this into `PriceOrderInput`, `PriceOrderOutput` and `PriceOrderFault` global elements in `<namespace>/<activity>`:

- `object` becomes an inline `complexType/sequence`
- `array` becomes a container element with a repeating `itemName` child
- `enum` becomes an inline `simpleType/restriction`
- `optional` becomes `minOccurs="0"`
- scalar types map to `xsd:string`, `xsd:int`, `xsd:long`, `xsd:boolean`, `xsd:decimal`, `xsd:date`, `xsd:dateTime`, ...

Example:

```yaml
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
      - { name: unitPrice, type: decimal }
  - { name: discountCode, type: string, optional: true }
```

Every activity also gets **Input Editor** and **Output Editor** tabs. The selected root element is stored in the activity model and used by the activity signature when present; no descriptor key is required. The runtime activity is responsible for honouring a custom element.

## Current limits

- `schemaVersion: 1` is the only supported descriptor version.
- Conditional rules (`visibleWhen`, `enabledWhen`, `requiredWhen`) are generated
  for shared-resource fields only; a rule cannot reference a field in another
  section.
- Activity property controls are text, password, combo, checkbox and radio;
  shared-resource fields add spinner, key/value table and file.
- The Input/Output Editor selection is design-time only: the runtime activity
  must honour a custom element itself.
- Runtime Java logic comes from templates; the schema, wiring and project layout
  are generated.

Platform, packaging and validation limits are in
[support-matrix.md](support-matrix.md); the roadmap is in
[SDK.md](SDK.md#roadmap).
