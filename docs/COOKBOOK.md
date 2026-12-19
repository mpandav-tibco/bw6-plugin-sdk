# Descriptor cookbook

One minimal, verified `palette.yaml` recipe per descriptor construct, for when you are designing a palette and asking "how do I declare X?". Copy a recipe into your `palette.yaml`, adjust the names, then check it without generating anything:

```bash
palettekit validate -d palette.yaml
```

(From a checkout without an install, use `python bin/palettekit validate -d palette.yaml`.)

Every recipe below is a complete `palette.yaml` (marked `<!-- cookbook:complete -->` in the source) unless it is explicitly labelled as a separate file you place next to `palette.yaml`, and every complete recipe is a validated `palette.yaml`. After the snippet, one line says what it produces in Studio. For the full prose reference see the [descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/), for activity logic see [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/), and for command options see the [CLI reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/CLI/).

## Palette identity

### Minimal palette

The smallest descriptor that loads: `schemaVersion: 1`, a `palette` with only the required `name` and `package`, and one activity.

<!-- cookbook:complete -->
```yaml
schemaVersion: 1
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    description: Prices an order.
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: one palette drawer labelled `Cookbook` with a single synchronous `PriceOrder` activity; omitted `displayName`, `namespace`, `version` and `provider` fall back to the palette `name`, `http://ns.example.com/bw/palette/cookbook`, `1.0.0` and `Example Corp`.

### Full palette block

Set every `palette` key when you want control over the drawer label, the EMF/XSD namespace, the bundle version and the vendor shown in Studio.

<!-- cookbook:complete -->
```yaml
palette:
  name: DemoTools
  displayName: Demo Tools
  package: com.acme.bw.demotools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.2.0
  provider: ACME Corp
activities:
  - name: PriceOrder
    description: Prices an order.
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: a `Demo Tools` drawer at version `1.2.0` from vendor `ACME Corp`, with activity IDs such as `bw.demotools.priceorder` and activity schemas in the `http://ns.acme.com/bw/palette/demotools` namespace.

### Palette, activity and shared-resource icons

Put a PNG (recommended 32x32, at most 1 MiB) at `icons/palette.png`, `icons/activity.png` and `icons/connection.png` next to `palette.yaml` and name it with `icon` on the palette, on an activity, or on a shared resource; an SVG path is rejected.

<!-- cookbook:complete -->
```yaml
palette:
  name: IconTools
  package: com.acme.bw.icontools
  icon: icons/palette.png
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    icon: icons/connection.png
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
activities:
  - name: FetchOrder
    icon: icons/activity.png
    description: Fetches an order.
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: your artwork instead of the generated initial-letter placeholders in the palette drawer, on the `FetchOrder` canvas/drawer icon, and on the `ApiConnection` shared-resource icons (16/32 for the palette, 16/32/48 for the activity, 16/48 for the shared resource).

### Palette documentation (nested)

Put `documentation` under `palette` when the generated HTML user guide should open with your own overview and off-site links; each link needs both `label` and `url`, and `url` must be an `http`/`https` URL.

<!-- cookbook:complete -->
```yaml
palette:
  name: DocTools
  package: com.acme.bw.doctools
  documentation:
    overview: What this palette does, in a paragraph or two.
    links:
      - { label: Project site, url: "https://example.com/palette" }
      - { label: Support, url: "https://example.com/support" }
activities:
  - name: PriceOrder
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: no Studio canvas change; the generated HTML guide (`palettekit docs` and the `doc/` folder in the distribution) opens with this `overview` and these `links`.

### Top-level documentation

Use the top-level `documentation` key instead of the nested one when you prefer palette-wide settings at the root; if both are given they are merged (the nested `overview` wins and links are combined without duplicates).

<!-- cookbook:complete -->
```yaml
palette:
  name: DocTools
  package: com.acme.bw.doctools
documentation:
  overview: What this palette does, in a paragraph or two.
  links:
    - { label: Project site, url: "https://example.com/palette" }
activities:
  - name: PriceOrder
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: no Studio canvas change; the generated HTML guide carries this top-level `overview` and `links` exactly as the nested spelling does.

### Demo application

Name the sample BW application folder with `demo.appDir` (create a `bwapp/` folder next to `palette.yaml` containing the sample application) when the palette should ship a runnable demo and `palettekit test` should run `.bwt` tests from it.

<!-- cookbook:complete -->
```yaml
palette:
  name: DemoTools
  package: com.acme.bw.demotools
demo:
  appDir: bwapp
activities:
  - name: PriceOrder
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: no Studio canvas change; `build` copies `bwapp/` into the demo archive under `demo/bw-app/` and `palettekit test` reads its `.bwt` tests there (omit `demo` entirely if you let `palettekit test --generate-demo` create the app instead).

## Activity kinds and schema mode

### Sync activity (the default `kind`)

Omit `kind` (or write `kind: sync`) for a request/response activity whose logic you implement as `execute(input)` returning the output.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    description: Prices an order.
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
    fault:
      - { name: reason, type: string, optional: true }
```

Produces: a palette activity you drag onto a process canvas; at runtime PaletteKit generates a typed base class plus your user-owned `PriceOrderSynchronousActivity`, and a thrown exception becomes a fault carrying its message.

### Async activity

Use `kind: async` when the activity should return immediately and resume the process later through the BW async callback.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: SubmitJob
    kind: async
    description: Submits a long-running job and resumes when it completes.
    input:
      - { name: jobPayload, type: string }
    output:
      - { name: jobId, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
```

Produces: an async activity palette entry; the generated user-owned `SubmitJobAsynchronousActivity` skeleton starts the work and calls `controller.setDone` when the result is ready.

### Starter activity

Use `kind: starter` for an event source that starts a new process instance per event; a starter has no input schema, only `output` expressed as the event payload.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: WatchEvents
    kind: starter
    description: Watches an event stream and starts a process for every event.
    properties:
      - { name: eventName, label: Event Name, default: "orders" }
    output:
      - { name: eventId, type: string }
      - { name: payload, type: string }
```

Produces: a process-starter palette entry; the generated user-owned `WatchEventsEventSource` emits one process instance per event with the typed output above.

### Signal-in activity and its aliases

Use `kind: signalin` for a Signal-In event source inside a running process (same typed event-source runtime as a starter, but registered as `Signalin`/`Signal-In` at design time); `signal-in` and `signal_in` are accepted aliases and are normalised to `signalin`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: OrderSignalled
    kind: signalin
    output:
      - { name: signalId, type: string }
  - name: ShipmentSignalled
    kind: signal-in
    output:
      - { name: signalId, type: string }
  - name: PaymentSignalled
    kind: signal_in
    output:
      - { name: signalId, type: string }
```

Produces: three Signal-In palette entries, each a typed `<Activity>EventSource` waiting in a process for its signal and continuing with the `signalId` output when `emit(output)` is called.

### Inline schema (`schema: inline`)

Write `schema: inline` (the default) when the `input`/`output`/`fault` lists in the descriptor are the fixed schema and no Input/Output Editor tabs should be generated.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    kind: sync
    schema: inline
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
    fault:
      - { name: reason, type: string }
```

Produces: a fixed-schema activity with `PriceOrderInput`/`PriceOrderOutput`/`PriceOrderFault` elements and no Input/Output Editor tabs in Studio.

### Dynamic schema (`schema: dynamic`)

Write `schema: dynamic` when the designer should pick the input/output element per activity instance in Studio's Input/Output Editor; the `input`/`output` lists then are only the default shape used when nothing is picked.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: RouteMessage
    kind: sync
    schema: dynamic
    description: Routes a message using a schema chosen in the Input/Output Editor.
    input:
      - { name: message, type: string }
    output:
      - { name: routedMessage, type: string }
```

Produces: an activity with Input and Output Editor tabs in Studio (plus the generated editor/schema-tree classes); the picked QName is stored in the activity model and your runtime logic must honour a custom element itself.

### Activity description, documentation, runtimeTemplate and resource

Use `description` for the palette tooltip, the string `documentation` for the longer text on the generated-docs page, `runtimeTemplate` to select a built-in runtime variant (`sync`, `async`, `starter`, `signalin`, or your own template directory), and activity-level `resource` to bind a declared shared resource.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
activities:
  - name: FetchOrder
    kind: sync
    description: Fetches an order.
    documentation: Longer text shown only on this activity's page in the generated HTML user guide, under the short description.
    runtimeTemplate: sync
    resource: ApiConnection
    properties:
      - { name: apiConnection, resource: ApiConnection }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: the `FetchOrder` tooltip and docs page text, the built-in synchronous runtime template, and an `apiConnection` picker property bound to `ApiConnection`, so the picked instance is available to the activity logic in Studio.

## Input, output and fault fields

### Every scalar field type

Declare any of `string`, `password`, `int`, `integer`, `long`, `short`, `boolean`, `bool`, `decimal`, `double`, `float`, `date`, `datetime`, `time`, `anyuri` or `file` as a field `type` in `input`, `output` or `fault` (the default type is `string`).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: AllScalars
    input:
      - { name: fString, type: string }
      - { name: fPassword, type: password }
      - { name: fInt, type: int }
      - { name: fInteger, type: integer }
      - { name: fLong, type: long }
      - { name: fShort, type: short }
      - { name: fBoolean, type: boolean }
      - { name: fBool, type: bool }
      - { name: fDecimal, type: decimal }
      - { name: fDouble, type: double }
      - { name: fFloat, type: float }
      - { name: fDate, type: date }
      - { name: fDateTime, type: datetime }
      - { name: fTime, type: time }
      - { name: fAnyuri, type: anyuri }
      - { name: fFile, type: file }
    output:
      - { name: total, type: decimal }
```

Produces: an `AllScalarsInput` element where each field maps to its XSD scalar (`xsd:string` for `string`/`password`/`file`, `xsd:int`, `xsd:long`, `xsd:boolean`, `xsd:decimal`, `xsd:date`, `xsd:dateTime`, and so on) and, for sync activities, a matching typed field in the `Input` Java class.

### Optional and enumerated fields

Add `optional: true` for a field that may be absent (`minOccurs="0"` in the generated XSD), and `enum: [...]` on a `string` field to restrict it to a fixed list of values rendered as an inline enumeration.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    input:
      - { name: orderId, type: string }
      - { name: segment, type: string, enum: [GOLD, SILVER, BRONZE] }
      - { name: discountCode, type: string, optional: true }
    output:
      - { name: total, type: decimal }
```

Produces: `segment` as an inline `simpleType/restriction` enumeration (`GOLD`/`SILVER`/`BRONZE`) and `discountCode` with `minOccurs="0"`, so mappings in Studio treat the code as nullable and the segment as a closed list.

### Nested object fields

Use `type: object` with a nested `fields` list for a structured child element such as a customer record.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    input:
      - name: customer
        type: object
        fields:
          - { name: customerId, type: string }
          - { name: segment, type: string, enum: [GOLD, SILVER] }
    output:
      - { name: total, type: decimal }
```

Produces: an inline `complexType/sequence` for `customer` under `PriceOrderInput`, and a nested typed `Customer` object with `getCustomerId()`/`getSegment()` in the sync `Input` class.

### Array fields: of objects and of scalars

Use `type: array` with `itemName` plus nested `fields` for a repeating structured child, or with a scalar `itemType` (and no `fields`) for a repeating simple value such as a list of tags.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: PriceOrder
    input:
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
      - { name: tags, type: array, itemType: string }
    output:
      - { name: total, type: decimal }
```

Produces: a repeating `item` child element under `items` (typed `Item` rows with `getSku()`/`getQuantity()` in Java) and a repeating simple `tags` element, both generated as container elements in the activity XSD.

## Activity properties

### Singular `property` and the `properties` list

Write one property as a single mapping under `property`, or several under the `properties` list; declare them on separate activities (if both keys appear on one activity the loader uses `properties` and ignores `property`).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: WithSingular
    property: { name: taxRate, label: Tax Rate (%), default: "8.25" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
  - name: WithList
    properties:
      - { name: mode, label: Mode, default: "fast" }
      - { name: retries, label: Retries, type: int, default: "3" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: total, type: decimal }
```

Produces: `taxRate` on `WithSingular` and `mode`/`retries` on `WithList` in each activity's General tab, each as a typed model attribute readable from logic via `activityConfig.get<Property>()`.

### Every property type

A property `type` is `string` (the default), `password`, `int`/`integer`, `long`, `short`, `boolean`/`bool`, `double`, `float` or `decimal`; give each property a `label`, a `tooltip` (hover text) and a string `default` where useful.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: TypedProps
    properties:
      - { name: pString, label: String, type: string, default: "abc", tooltip: "A plain string" }
      - { name: pPassword, label: Password, type: password }
      - { name: pInt, label: Int, type: int, default: "3" }
      - { name: pInteger, label: Integer, type: integer, default: "4" }
      - { name: pLong, label: Long, type: long, default: "5" }
      - { name: pShort, label: Short, type: short, default: "6" }
      - { name: pBoolean, label: Boolean, type: boolean, default: "true" }
      - { name: pBool, label: Bool, type: bool, default: "false" }
      - { name: pDouble, label: Double, type: double, default: "1.5" }
      - { name: pFloat, label: Float, type: float, default: "2.5" }
      - { name: pDecimal, label: Decimal, type: decimal, default: "3.5" }
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

Produces: one General-tab control per property with the inferred widget (checkbox for boolean types, spinner for `int`/`integer`/`short`, password field for `password`, text otherwise, including `long`) and the declared default seeded into the model.

### Property resource references

Bind a property to a declared shared resource with `type: resourceref`/`resource`/`sharedresource` plus `resource:` or the `resourceRef:` spelling, or to an external BW resource type with `resourceType:` (aliases `resource_type:` and `qname:`) holding a `{namespace}LocalName` QName.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
activities:
  - name: FetchOrder
    properties:
      - { name: connA, label: Connection A, type: resourceref, resource: ApiConnection }
      - { name: connB, label: Connection B, type: resource, resourceRef: ApiConnection }
      - { name: connC, label: Connection C, type: sharedresource, resource: ApiConnection }
      - name: sslProp
        label: SSL Config
        resourceType: "{http://example.com/types}SslConfig"
      - name: sslQname
        label: SSL QName
        qname: "{http://example.com/types}SslConfig"
      - name: sslSnake
        label: SSL Snake
        resource_type: "{http://example.com/types}SslConfig"
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: shared-resource pickers for `connA`/`connB`/`connC` (each bound to the declared `ApiConnection` type) and native BW resource pickers for the three external-QName properties in the General tab.

### Tabs: `general` and `advanced`

Put a property on the Advanced tab with `tab: advanced` (the default is `tab: general`); the Advanced section and its registration are generated only when at least one property declares it.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - { name: endpoint, label: Endpoint, tab: general, default: "https://example.com" }
      - { name: timeout, label: Timeout (s), type: int, default: "30", tab: advanced, tooltip: "Optional field used to correlate calls." }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: `endpoint` on the generated General tab and `timeout` on a generated Advanced tab (Studio shows the Advanced tab only because an advanced property exists), with its tooltip as hover text.

### Combo values from `enum`, `options` and `radio`

Fill a read-only combo from a static `enum` list (the `options:` spelling is an accepted alias) with `control: combo`, or render the same list as a radio group with `control: radio` (`radio` is not a module property by default; `moduleProperty: true` on a radio renders a combo instead).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - { name: modeCombo, label: Mode (combo), control: combo, enum: [Fast, Safe], default: Fast }
      - { name: modeOptions, label: Mode (options), options: [Slow, Safe], default: Slow }
      - { name: modeRadio, label: Mode (radio), control: radio, enum: [A, B], moduleProperty: false, default: A }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a combo for `modeCombo` and one for `modeOptions` (both closed lists, module-property capable) and a radio group for `modeRadio` in the General tab.

### Module-property binding

Leave `moduleProperty: true` (the default, also spelled `module_property:`) to wrap a scalar control with BW's module-property chooser and clear icons, or set it to `false` for a plain per-activity value that cannot come from a module property.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - { name: endpoint, label: Endpoint, moduleProperty: true, default: "https://example.com" }
      - { name: plainHost, label: Plain Host, moduleProperty: false, default: "localhost" }
      - { name: snakeHost, label: Snake Host, module_property: false, default: "example.com" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: module-property chooser icons next to `endpoint` only; `plainHost` and `snakeHost` render as plain controls whose values are stored on the activity instance itself.

### Text, password and checkbox controls

Declare `control: text`, `control: password` or `control: checkbox` explicitly when you want that widget regardless of inference (boolean properties infer `checkbox`, `password` type infers the password field, everything else infers text).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - { name: host, label: Host, control: text, default: "localhost" }
      - { name: apiKey, label: API Key, type: password, control: password }
      - { name: useTls, label: Use TLS, type: boolean, control: checkbox, default: "true" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a text box for `host`, a masked password field for `apiKey` and a check box for `useTls` in the General tab, all module-property capable.

### Spinner control with validation bounds

Use `control: spinner` on an `int`/`integer`/`short` property and bound it with `validation: {min, max}`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - name: retries
        label: Retries
        type: int
        control: spinner
        validation: { min: 0, max: 10 }
        default: "3"
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a spinner for `retries` clamped to 0-10 in Studio; out-of-range values cannot be typed or spun to.

### File and directory choosers

Use `control: file` for a file picker (with `fileExtensions` filter patterns such as `"*.json"` and an optional `fileDialogTitle`) and `control: directory` for a folder picker (`fileDialogTitle` only); both are string properties holding the picked path.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: LoadConfig
    properties:
      - name: configFile
        label: Config File
        control: file
        fileExtensions: ["*.json", "*.xml"]
        fileDialogTitle: Choose configuration file
        tooltip: "JSON or XML configuration file."
      - name: workDir
        label: Working Directory
        control: directory
        fileDialogTitle: Choose working directory
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

Produces: a text field with a Browse button for `configFile` (dialog filtered to `*.json`/`*.xml` under the given title) and one for `workDir` picking a folder instead of a file.

### Datetime control

Use `control: datetime` for a string holding an ISO-8601 `yyyy-MM-dd'T'HH:mm:ss` value (empty means unset), edited with BW's calendar/time field; it cannot be a module property, so declare `moduleProperty: false`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: ScheduleRun
    properties:
      - name: runAt
        label: Run At
        type: string
        control: datetime
        moduleProperty: false
        default: "2026-01-01T09:00:00"
        tooltip: "When the run starts (ISO-8601)."
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

Produces: a calendar-plus-time picker for `runAt` in the General tab (no module-property icons), with the model value synced manually between the widgets and the activity.

### Table control

Use `control: table` with a non-empty `columns` list (`name` required per column, plus `label`, `type`, `width` and `editor: text|checkbox`) to edit typed rows stored as a generated row-object list; the property type must be `string` (or omitted), it takes no `default`, and it cannot be a module property.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: SendRequest
    properties:
      - name: headers
        label: Headers
        control: table
        moduleProperty: false
        tooltip: "HTTP headers sent with the call (typed rows)."
        columns:
          - { name: name, label: Name, type: string, width: 200, editor: text }
          - { name: value, label: Value, type: string, width: 200 }
          - { name: retries, label: Retries, type: int, width: 80 }
          - { name: enabled, label: Enabled, type: boolean, editor: checkbox, width: 80 }
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

Produces: an editable typed table for `headers` in Studio; logic reads rows via `activityConfig.getHeaders()` where each row exposes `getName()`/`getRetries()`/`isEnabled()`, and rows start empty.

### Activity-reference control

Use `control: activityReference` to pick another activity in the same process (the model value is that activity's name as a plain string), optionally restricted with `activityFilter` activity type names; it cannot be a module property.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: SignalOther
    properties:
      - name: targetActivity
        label: Target Activity
        control: activityReference
        moduleProperty: false
        activityFilter: [Timer, Invoke]
        tooltip: "Activity this run signals (name stored)."
      - name: anyActivity
        label: Any Activity
        control: activityReference
        moduleProperty: false
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

Produces: an activity picker for `targetActivity` limited to `Timer`/`Invoke` activities in the process (omit `activityFilter`, as on `anyActivity`, to accept every activity), with `activityConfig.getTargetActivity()` returning the picked name at runtime.

### Button control

Use `control: button` for a push button that runs your own design-time handler in `logic/design/<Activity><PropertyCap>ButtonHandler.java` (the property name with its first letter capitalized); a button is not a model property, so only `name`, `label`, `tooltip`, `tab`, `visibleWhen` and `enabledWhen` may be declared with it (no `type`, `default` or `moduleProperty`).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchOrder
    properties:
      - { name: useTest, label: Test After Fetch, type: boolean, default: "true" }
      - name: testConnection
        label: Test Connection
        control: button
        tooltip: "Checks the endpoint now."
        visibleWhen: { field: useTest, equals: true }
        enabledWhen: { field: useTest, equals: true }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a `Test Connection` button (no label control or model attribute) shown and enabled only while `useTest` is checked; clicking it creates a new handler instance and calls `onClick(shell, model)` on the UI thread inside a recording command.

## Conditional rules and dynamic combo values

### Field rules: `visibleWhen`, `enabledWhen`, `requiredWhen`

Drive one shared-resource field from another field in the same section with a rule mapping (`field` plus `equals`, `notEquals`/`not_equals` or `in`): `visibleWhen` hides the field, `enabledWhen` enables/disables it, and `requiredWhen` appends ` *` to its label while the rule matches.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: authMode, type: string, label: Auth Mode, enum: [BASIC, OAUTH], default: BASIC }
      - name: username
        type: string
        visibleWhen: { field: authMode, equals: BASIC }
      - name: tokenUrl
        type: string
        enabledWhen: { field: authMode, notEquals: BASIC }
      - name: clientSecret
        type: password
        requiredWhen: { field: authMode, in: [OAUTH] }
      - name: oauthHint
        type: string
        visibleWhen: { field: authMode, not_equals: BASIC }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: in the `ApiConnection` editor, `username` appears only for `BASIC` (and `oauthHint` only when the mode is not `BASIC`), `tokenUrl` is editable only when the mode is not `BASIC`, and `clientSecret` gains a required ` *` marker under `OAUTH`; rules re-evaluate when `authMode` changes.

### Property rules

Apply the same three rules to activity properties, referencing another property in the same tab whose control can be read by the generated UI (boolean/checkbox, string text, or combo/enum string); `requiredWhen` is rejected on a `button`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchData
    properties:
      - { name: authType, label: Auth Type, enum: [NONE, BASIC], default: "NONE" }
      - name: username
        label: Username
        visibleWhen: { field: authType, equals: BASIC }
        requiredWhen: { field: authType, equals: BASIC }
      - { name: useProxy, label: Use Proxy, type: boolean, default: "false" }
      - name: proxyHost
        label: Proxy Host
        enabledWhen: { field: useProxy, equals: true }
    input:
      - { name: requestId, type: string }
    output:
      - { name: status, type: string }
```

Produces: `username` hidden unless auth is `BASIC` (and marked required then), and `proxyHost` visible but disabled until `useProxy` is checked, all re-evaluated live in the General tab.

### Rule aliases

The loader also accepts `showWhen`/`show_when`/`shownWhen` as spellings of `visibleWhen`, `visible_when` for `visibleWhen`, `enabled_when` for `enabledWhen`, `required_when` for `requiredWhen`, `inValues`/`values` for the `in` list, and `name:` instead of `field:` to name the controlling field.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - { name: authMode, type: string, enum: [BASIC, OAUTH], default: BASIC }
      - name: shownByShowWhen
        type: string
        showWhen: { field: authMode, equals: BASIC }
      - name: shownByShowSnake
        type: string
        show_when: { field: authMode, equals: OAUTH }
      - name: shownByVisibleSnake
        type: string
        visible_when: { field: authMode, equals: BASIC }
      - name: enabledBySnake
        type: string
        enabled_when: { name: authMode, inValues: [OAUTH] }
      - name: requiredBySnake
        type: string
        required_when: { field: authMode, values: [OAUTH] }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: the same live show/enable/require behaviour as the canonical spellings in the `ApiConnection` editor, driven entirely by the alias keys above (`shownWhen` is another spelling of `visibleWhen`, see "Aliases").

### `valuesFrom` another property

Fill a combo at design time from another property of the same activity with `valuesFrom: {property: <name>}` (a plain string is also accepted as the property name); the source property must be declared on the activity and must not be a button or the property itself.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: CallApi
    properties:
      - { name: operationList, label: Operations, default: "GET,POST,PUT" }
      - name: operation
        label: Operation
        valuesFrom: { property: operationList }
        default: GET
    input:
      - { name: request, type: string, optional: true }
    output:
      - { name: statusCode, type: int }
```

Produces: `operation` as a combo repopulated from the comma-separated `operationList` value whenever the section refreshes or `operationList` changes, keeping the current selection.

### `valuesFrom` a shared-resource field (including a dotted path)

Fill a combo from a field of a shared resource with `valuesFrom: {resource: <Name>, field: <path>}`, where `field` may be a dotted path into a nested `object` field (`advanced.operations` resolves to the flattened `advancedOperations` EMF attribute).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: operations, type: string, label: Operations, default: "GET,POST" }
      - name: advanced
        type: object
        label: Advanced
        fields:
          - { name: operations, type: string, label: Advanced Operations, default: "PUT,DELETE" }
activities:
  - name: CallApi
    resource: ApiConnection
    properties:
      - name: operation
        label: Operation
        valuesFrom: { resource: ApiConnection, field: operations }
      - name: advancedOperation
        label: Advanced Operation
        valuesFrom: { resource: ApiConnection, field: advanced.operations }
    input:
      - { name: request, type: string, optional: true }
    output:
      - { name: statusCode, type: int }
```

Produces: two combos in the activity editor fed live from the picked `ApiConnection` instance — `operation` from its `operations` string (split on commas/semicolons/newlines) and `advancedOperation` from the nested `advanced.operations` field — refreshing when a different resource is picked.

## Shared resources

### Minimal shared resource

Declare a shared resource under `sharedResources` with a `name` (the type activities reference), a `displayName` (the editor/wizard title, defaulting to `name`) and a `fields` list like the minimal example in the descriptor reference.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
      - { name: apiKey, type: password, label: API Key }
      - { name: timeout, type: int, default: "30000", optional: true }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: an `ApiConnection` shared-resource type with its own model/design/runtime bundles; pick `API Connection` in a BW project and Studio shows a form editor with `baseUrl`, a masked `apiKey` and an optional `timeout`.

### The `shared_resources` spelling

The top-level snake-case key `shared_resources` is accepted everywhere `sharedResources` is (the camelCase key wins if both are present).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
shared_resources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: exactly the same `ApiConnection` shared resource and `FetchOrder` resource binding in Studio as the `sharedResources` spelling.

### Shared-resource field basics: sections, order and visibility

On a shared-resource field use `label` (defaults to the humanised name), `tooltip`, `default`, `optional: true`, `section` (form section, default `General`), `priority` (higher renders first within its section), `placeholder` (hint in an empty text control), `readOnly: true` (bound and saved, not editable), `hidden: true` (kept in the model, not rendered) and `moduleProperty: false` (also spelled `module_property: false`) to opt out of the BW module-property chooser.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - name: baseUrl
        type: string
        label: Base URL
        tooltip: Root URL of the service.
        section: Connection
        priority: 20
        placeholder: "https://api.example.com"
        default: "https://example.com"
      - { name: region, type: string, label: Region, section: Connection, priority: 10, readOnly: true, default: us-east-1 }
      - { name: legacyHost, type: string, label: Legacy Host, section: Connection, hidden: true, default: "old.example.com" }
      - { name: tenant, type: string, label: Tenant, section: Connection, default: default, moduleProperty: false }
      - { name: locale, type: string, label: Locale, section: Connection, default: en, module_property: false }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a `Connection` section in the `ApiConnection` editor ordered by `priority` (`baseUrl` first with its placeholder hint, then read-only `region`), no control for the hidden `legacyHost`, and no module-property chooser on `tenant`/`locale`.

### Shared-resource field controls

A shared-resource field `control` is `text`, `password`, `combo`, `checkbox`, `spinner`, `keyvalue` (a name/value table editing a JSON-object string) or `file` (text field with a Browse button); when omitted the widget is inferred from the type/`enum` (boolean to checkbox, integer types to spinner, `enum` string to combo, `password` type to password text).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - { name: host, type: string, control: text, default: "localhost" }
      - { name: apiKey, type: password, control: password }
      - { name: region, type: string, control: combo, enum: [us-east-1, eu-west-1], default: us-east-1 }
      - { name: enabled, type: boolean, control: checkbox, default: "true" }
      - { name: retries, type: int, control: spinner, default: "3" }
      - { name: headers, type: string, control: keyvalue }
      - { name: trustStore, type: string, control: file }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: one control per field in the `ApiConnection` editor — text, masked password, read-only combo for `region`, check box, spinner, the key/value headers table, and a file field with Browse for `trustStore`.

### Field validation

Bound a spinner with `validation: {min, max}` on an integer field, or check a text field live with `validation: {regex, message}` where `message` is shown as the tooltip when the value does not match.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - name: port
        type: int
        validation: { min: 1, max: 65535 }
        default: "443"
      - name: endpoint
        type: string
        validation: { regex: "^https?://", message: "Must start with http:// or https://" }
        default: "https://example.com"
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a `port` spinner clamped to 1-65535 and an `endpoint` text field whose tooltip warns until the value starts with `http://` or `https://` in the editor.

### Groups and `valueMap`

Wrap fields in a collapsible form group with `group:` (a plain string is shorthand for `{name: <string>}`, or give the mapping `{name, label, collapsed}`), and let `valueMap: {field: <other>, values: {<key>: <value>}}` listen to another field and write the mapped value into this field.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - { name: scheme, type: string, enum: [HTTP, HTTPS], default: HTTPS }
      - name: port
        type: int
        default: "443"
        valueMap: { field: scheme, values: { HTTP: 8080, HTTPS: 443 } }
      - { name: userName, type: string, group: { name: credentials, label: Credentials, collapsed: true } }
      - { name: passWord, type: password, group: credentials }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: changing `scheme` rewrites `port` to 8080/443 through the `valueMap`, and `userName`/`passWord` sit together in a collapsed-by-default `Credentials` group inside the section.

### Array field with table columns

Give a shared-resource `array` field nested `fields` (with `itemName`) and customise its generated table with `columns` entries (`name` required, plus `label`, `type`, `width`, `editor: text|checkbox`).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - name: tags
        type: array
        itemName: tag
        label: Tags
        section: Advanced
        columns:
          - { name: tagName, label: Tag, type: string, width: 220 }
          - { name: enabled, label: Enabled, type: boolean, editor: checkbox, width: 80 }
        fields:
          - { name: tagName, type: string }
          - { name: enabled, type: boolean, default: "true" }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: an editable tags table (`Tag` text column 220 wide, `Enabled` check-box column 80 wide) in the `Advanced` section of the `ApiConnection` editor, persisted as typed table rows.

### Nested object field in a shared resource

Use `type: object` with nested `fields` on a shared-resource field to model a configuration object; its leaves flatten to scalar EMF attributes (`advanced.operations` becomes `advancedOperations`), so rules and `valuesFrom` dotted paths can address them.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - name: advanced
        type: object
        label: Advanced
        fields:
          - { name: operations, type: string, label: Operations, default: "GET,POST" }
          - { name: retries, type: int, label: Retries, default: "3" }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: flattened `advancedOperations`/`advancedRetries` attributes in the `ApiConnection` model with labelled controls in the editor (and a dotted `advanced.operations` path usable from `valuesFrom`).

### Native BW resource reference fields

Point a `string` field at an external BW shared-resource type with `resourceType:` (aliases `resource_type:` and `qname:`) holding a `{namespace}LocalName` QName — `resourceFileExtension:` is then required and may not appear on its own — and choose `resourceViewer: resource` (default) or `resourceViewer: identity` for an identity-reference viewer; `optional: true` makes the generated BW dependency optional instead of mandatory.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    fields:
      - name: sslClient
        type: string
        label: SSL Client
        optional: true
        resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
        resourceFileExtension: sslClientResource
        resourceViewer: resource
      - name: identityProvider
        type: string
        label: Identity Provider
        optional: true
        resource_type: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration"
        resourceFileExtension: userIdResource
        resourceViewer: identity
      - name: trustStore
        type: string
        label: Trust Store
        optional: true
        qname: "{http://example.com/types}TrustStore"
        resourceFileExtension: trustStoreResource
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: native BW resource pickers in the `ApiConnection` editor (named-resource viewer for `sslClient`/`trustStore`, identity viewer for `identityProvider`); at runtime `get<Field>Reference()` returns BW's `ResourceReference` whose `getResource()` is BW's own object (for SSL, its `getIdentityTrust().getSSLContext()`).

### Test connection

Set `testConnection: true` (button label defaults to `Test Connection`) or `testConnection: {label: <text>}` to add a design-time probe button to a shared-resource editor; the resource must declare at least one field, and your tester class lives in `logic/design/<Resource>ConnectionTester.java`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    testConnection: true
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
  - name: PingConnection
    testConnection: { label: "Ping the API" }
    fields:
      - { name: host, type: string, default: "localhost" }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a `Test Connection` push button under `ApiConnection`'s fields (and a `Ping the API` button for `PingConnection`); clicking runs your `test(config)` implementation on a background thread and shows `OK`/`Failed` plus its message next to the button.

## Custom tabs and sections

### `customTabs` on an activity

Declare extra hand-written property tabs with `customTabs: [{name, label}]` (`label` defaults to `name`; `General`/`Advanced`/`Input`/`Output` are reserved) and put model-only properties on them with `tab: <custom tab name>` — you bind those in your own `logic/design/<Activity><Tab>Section.java`, and conditional rules are rejected on such properties.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: FetchReport
    description: Fetches a report with an optional hand-written Diagnostics tab.
    customTabs:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com/reports" }
      - { name: debugLevel, label: Debug Level, default: INFO, tab: Diagnostics }
      - { name: traceFile, label: Trace File, tab: Audit }
    input:
      - { name: reportId, type: string }
    output:
      - { name: reportText, type: string }
```

Produces: the generated General tab for `endpoint` plus hand-written `Diagnostics` and `Audit` tabs in Studio (registered after General/Advanced in `plugin.xml`); `debugLevel`/`traceFile` exist as model attributes with typed getters but no generated control.

### `customSections` on a shared resource

Declare hand-written form sections with `customSections: [{name, label}]` (the shared-resource analogue of `customTabs`; `General` is reserved) and put model-only fields on them with `section: <custom section name>` — bind them in your own `logic/design/<Resource><Section>Section.java`, and conditional rules are rejected on/to such fields.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: ApiConnection
    customSections:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }
    fields:
      - { name: baseUrl, type: string, default: "https://example.com" }
      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }
      - { name: traceFile, type: string, label: Trace File, section: Audit }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: the generated main form for `baseUrl` plus hand-written `Diagnostics` and `Audit` sections in the `ApiConnection` editor; `debugLevel`/`traceFile` are model attributes bound only by your section classes.

## Schema import

### Import XSD elements: `inputSchema`, `outputSchema`, `faultSchema`

Instead of an inline field list, import one from an XSD file next to `palette.yaml` with `{file, element}` on `inputSchema`/`outputSchema`/`faultSchema` (exactly one of `element`/`message`, mutually exclusive with the matching inline list); place the schema at `schemas/orders.xsd` (its local `common.xsd` include is followed).

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: GetOrder
    kind: sync
    inputSchema: { file: schemas/orders.xsd, element: OrderRequest }
    outputSchema: { file: schemas/orders.xsd, element: OrderResponse }
    faultSchema: { file: schemas/orders.xsd, element: OrderFault }
```

Produces: the same generated `GetOrderInput`/`Output`/`Fault` XSD elements and typed beans as if the fields were written inline, converted at load time; the designer UI keeps the `*Schema` keys untouched and shows the imported fields read-only.

### Import from WSDL: `message` and `element`

For a WSDL file select a message with `{file, message}` (its single element-typed part names the root element) or a global element of the inline `types` schemas with `{file, element}`; place the contract at `schemas/service.wsdl`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: LookupOrder
    kind: sync
    inputSchema: { file: schemas/service.wsdl, message: GetOrder }
    outputSchema: { file: schemas/service.wsdl, element: GetOrderResponse }
```

Produces: `LookupOrder` input/output fields imported from the WSDL contract (`GetOrder` message part `GetOrderRequest`, element `GetOrderResponse`) exactly as inline fields, usable in Studio mappings without writing the field lists yourself.

## Inheritance and multi-file descriptors

### Abstract activity template and `extends`

Mark a template activity `abstract: true` (validated at load, never generated) and inherit from it in a concrete activity with `extends: <Name>`; scalar keys the child omits are inherited, `properties`/`input`/`output`/`fault` merge by entry `name` (a child entry overrides the parent's in its position, additions follow), and the child's effective `kind` must equal the parent's.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
activities:
  - name: BaseCall
    abstract: true
    kind: sync
    description: Base activity template shared by the concrete calls.
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com" }
      - { name: timeout, label: Timeout (s), type: int, default: "30", tab: advanced }
    input:
      - { name: correlationId, type: string }
    output:
      - { name: result, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
  - name: FetchOrder
    extends: BaseCall
    description: Fetches an order by id.
    properties:
      - { name: timeout, label: Timeout (s), type: int, default: "60", tab: advanced }
      - { name: retries, label: Retries, type: int, default: "3" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: confirmation, type: string, optional: true }
```

Produces: only the concrete `FetchOrder` palette entry in Studio (no `BaseCall` bundles or palette entry); it shows the inherited `endpoint`/`correlationId`/`result`/`errorCode` with `timeout` overridden to 60 and `retries`/`orderId`/`confirmation` added.

### Abstract shared-resource template and `extends`

Apply the same `abstract: true`/`extends: <Name>` pattern to shared resources: the abstract resource is never generated (and a concrete activity may not bind to it directly), `fields` merge by name, and `displayName`/`icon`/`customSections`/`testConnection` inherit as scalars/lists.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  package: com.acme.bw.cookbook
sharedResources:
  - name: BaseConnection
    abstract: true
    displayName: Base Connection
    fields:
      - { name: host, type: string, label: Host, default: localhost }
      - { name: port, type: int, label: Port, default: "8080" }
      - { name: timeout, type: int, label: Timeout (ms), default: "30000", optional: true }
  - name: ApiConnection
    extends: BaseConnection
    displayName: API Connection
    fields:
      - { name: port, type: int, label: Port, default: "8443" }
      - { name: apiKey, type: password, label: API Key, optional: true }
activities:
  - name: FetchOrder
    resource: ApiConnection
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: only the concrete `ApiConnection` shared resource in Studio, with inherited `host`/`timeout`, `port` overridden to 8443 in the parent's position, and the added `apiKey` field; `BaseConnection` itself never appears.

### Split a descriptor with `ref:`

Keep `palette.yaml` as a thin manifest and load entries from sibling files with `ref:` in `activities`/`sharedResources` (paths relative to `palette.yaml`); the fragment file content is the entry mapping itself, or wrapped under `activity:`/`sharedResource:` if you prefer, and inheritance resolves across the loaded entries.

<!-- cookbook:complete -->
```yaml
schemaVersion: 1
palette:
  name: FileSplit
  package: com.acme.bw.filesplit
sharedResources:
  - ref: ./sharedresources/http-connection.yaml
activities:
  - ref: ./activities/call-api.yaml
  - ref: ./activities/poll-events.yaml
```

Separate file `sharedresources/http-connection.yaml` (a plain shared-resource mapping):

```yaml
name: HTTPConnection
displayName: HTTP Connection
fields:
  - { name: host, type: string, label: Host, default: "localhost" }
  - { name: port, type: int, label: Port, default: "8080" }
```

Separate file `activities/call-api.yaml` (a plain activity mapping):

```yaml
name: CallApi
description: Calls an HTTP endpoint through the shared HTTP connection.
kind: sync
resource: HTTPConnection
properties:
  - { name: path, label: Path, default: "/orders" }
input:
  - { name: requestBody, type: string, optional: true }
output:
  - { name: statusCode, type: int }
```

Separate file `activities/poll-events.yaml` (the wrapped form, unwrapped by the loader):

```yaml
activity:
  name: PollEvents
  description: Starter that polls for events using the shared HTTP connection.
  kind: starter
  resource: HTTPConnection
  properties:
    - { name: intervalSec, label: Poll Interval (s), type: int, default: "30", tab: advanced }
  output:
    - { name: eventId, type: string }
```

Produces: a `File Split` palette in Studio with the `HTTPConnection` shared resource and the `CallApi` (sync) plus `PollEvents` (starter) activities, exactly as if everything were written inline in `palette.yaml` (create the three fragment files above next to it first).

## Aliases

The loader accepts these alias spellings in place of the canonical keys (the canonical spelling wins when both are set): `shared_resources` for `sharedResources`, `module_property` for `moduleProperty`, `resource_type` and `qname` for `resourceType`, `visible_when`/`showWhen`/`show_when`/`shownWhen` for `visibleWhen`, `enabled_when` for `enabledWhen`, `required_when` for `requiredWhen`, `not_equals` for `notEquals`, `inValues`/`values` for `in`, `name` for `field` in a rule, `options` for `enum` on a property, `display_name` for `displayName` (on the palette or a shared resource) and `app_dir` for `demo.appDir`.

<!-- cookbook:complete -->
```yaml
palette:
  name: Cookbook
  display_name: Cookbook Aliases
  package: com.acme.bw.cookbook
demo:
  app_dir: bwapp
sharedResources:
  - name: ApiConnection
    display_name: API Connection
    fields:
      - { name: authMode, type: string, enum: [BASIC, OAUTH], default: BASIC }
      - name: token
        type: string
        shownWhen: { field: authMode, equals: OAUTH }
activities:
  - name: FetchOrder
    resource: ApiConnection
    properties:
      - { name: authMode, type: string, enum: [BASIC, OAUTH], default: BASIC }
      - name: secret
        type: password
        shownWhen: { field: authMode, equals: OAUTH }
    input:
      - { name: orderId, type: string }
    output:
      - { name: status, type: string }
```

Produces: a drawer labelled `Cookbook Aliases`, a shared resource titled `API Connection`, a demo application read from `bwapp/`, and `token`/`secret` shown only when `authMode` is `OAUTH` - exactly as if the canonical `displayName`, `appDir` and `visibleWhen` spellings had been used.
