# Descriptor reference

`palette.yaml` is the single source of truth for a palette.

A machine-readable JSON Schema of this vocabulary is available:

```bash
palettekit schema            # print the schema
palettekit schema -o palette.schema.json
```

Editors can use it for YAML autocomplete and validation (for example with the
VS Code YAML extension), the designer UI serves it at `/api/schema`, and future
MCP clients can read the same schema to describe the available keys.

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

## `palette`

| Key | Required | Used for |
|---|---|---|
| `name` | yes | palette IDs, class prefixes, `bw.<name>` activity IDs |
| `displayName` | no | label in the Studio palette drawer |
| `package` | yes | Java package and Eclipse bundle IDs |
| `namespace` | no | EMF package URI and activity schema namespace |
| `version` | no | base version (a build timestamp is appended as the qualifier) |
| `provider` | no | bundle/feature vendor |

## `demo`

| Key | Used for |
|---|---|
| `appDir` | folder with the sample BW application and `.application` project |

## `sharedResources[]`

Optional shared resources that activities can bind to:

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
| `control` | `text`, `password`, `combo`, `checkbox`, `spinner`, `keyvalue` (auto when omitted) |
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

Rules (`visibleWhen`, `enabledWhen`, `requiredWhen`) share one grammar and
re-evaluate when the controlling field changes.

## `activities[]`

The descriptor accepts a full activity list. `palettekit build` currently emits one
activity per palette; `palettekit plan` renders all of them.

| Key | Required | Used for |
|---|---|---|
| `name` | yes | activity type name (`PriceOrder`), classes and schema element names |
| `description` | no | palette tooltip |
| `kind` | no | `sync` (default), `async` or `starter` (event source) |
| `schema` | no | `inline` (default) or `dynamic` (Input/Output Editor) |
| `resource` | no | shared resource name declared in `sharedResources`; valid for every kind |
| `property` / `properties` | no | activity properties shown in the General tab |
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

`name` drives the EMF attribute (`TaxRate`), `label` the UI label, `default`
the value used when the activity is created.

`property` creates one General-tab field. Use the `properties` list for more
than one field and set `tab: advanced` for the Advanced tab:

```yaml
properties:
  - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
  - { name: retryCount, label: Retry Count, default: "3", tab: advanced }
```

The descriptor and `plan` already model advanced fields; generating the
Advanced property section and its EMF features is the next codegen step.

### Schema fields

`input`, `output` and `fault` are lists of fields. A field is:

```yaml
- name: items            # element name
  type: array            # string | int | long | boolean | decimal | date | object | array
  itemName: item         # array item element name
  optional: true         # minOccurs=0
  enum: [A, B]           # inline string enumeration
  fields:                # children for object/array
    - { name: sku, type: string }
```

The generator turns this into `PriceOrderInput`, `PriceOrderOutput` and
`PriceOrderFault` global elements in `<namespace>/<activity>`:

Every activity also gets **Input Editor** and **Output Editor** tabs. The
selected root element is stored in the activity model and used by the activity
signature when present; no descriptor key is required.

- `object` becomes an inline `complexType/sequence`
- `array` becomes a container element with a repeating `itemName` child
- `enum` becomes an inline `simpleType/restriction`
- `optional` becomes `minOccurs="0"`
- scalar types map to `xsd:string`, `xsd:int`, `xsd:long`, `xsd:boolean`,
  `xsd:decimal`, `xsd:date`, `xsd:dateTime`, ...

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

## Current limits

- multiple activities per palette are supported; each activity is generated as
  its own bundle set and merged into the palette
- `starter`, `sync` and `async` activity kinds are supported
- each activity has one General-tab property plus a free-form Advanced
  configuration field
- shared resources can be declared and bound through Java Global Instance; a
  fully custom shared-resource palette is available as an example
- the runtime Java logic is a template; the schema, wiring and project layout
  are generated
- the embedded engine is still in progress

See the README roadmap and `SDK.md` for the full status.
