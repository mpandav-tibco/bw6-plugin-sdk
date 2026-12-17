# Descriptor reference

`palette.yaml` is the single source of truth for a palette: activities, their properties and schemas, shared resources and the optional demo application all come from one document.

A machine-readable JSON Schema of this vocabulary is available:

```bash
palettekit schema            # print the schema
palettekit schema -o palette.schema.json
```

Editors can use it for YAML autocomplete and validation (for example with the VS Code YAML extension), the designer UI serves it at `/api/schema`, and MCP clients can read the same schema to describe the available keys.

For the complete per-key table (type, required, allowed values, default and description for every object in the vocabulary), see the generated [descriptor reference](DESCRIPTOR-REFERENCE.md). It is rendered from the same schema as this page, so the table and the schema cannot drift; this page remains the prose guide.

Every descriptor has this shape:

```yaml
schemaVersion: 1        # optional; 1 is the only supported version
palette: ...            # required - identity of the plugin
activities: ...         # required - at least one
sharedResources: ...    # optional
demo: ...               # optional sample application
documentation: ...      # optional alternative location (see palette.documentation)
```

Entries in `activities` and `sharedResources` can be inlined or loaded from another file with `ref: ./path/to/entry.yaml`.

## `schemaVersion`, `ref:` entries and alias spellings

`schemaVersion` is optional and defaults to `1` when omitted. Only version `1` is supported (`1`, `"1"` and `"1.0"` load); any other value fails loading.

A `ref:` entry loads one activity or shared resource from another YAML file. The entry may contain only the `ref` key; the path is relative to `palette.yaml` (an absolute path is kept as-is), and the file holds a single entry mapping (a wrapping `activity:` / `sharedResource:` key is unwrapped). The file content replaces the entry entirely - sibling keys next to `ref:` are not merged in.

```yaml
schemaVersion: 1
palette: { name: RefTools, package: com.acme.bw.reftools }
activities:
  - ref: ./activities/fetch.yaml    # activities/fetch.yaml holds the Fetch activity entry
```

Several keys have alias spellings, which the loader accepts alongside the canonical camelCase name (the camelCase spelling wins when both are set): `shared_resources` for `sharedResources`, `module_property` for `moduleProperty`, `resource_type` and `qname` for `resourceType`, `resourceRef` for `resource`, `options` for `enum`, `display_name` for `displayName` (on the palette or a shared resource), `app_dir` for `demo.appDir`, and `visible_when` / `showWhen` / `show_when` / `shownWhen` for `visibleWhen` (plus `enabled_when` and `required_when`, and the rule-internal `not_equals`, `inValues` and `values` - see [Conditional rules](#conditional-rules)):

```yaml
palette: { name: AliasTools, package: com.acme.bw.aliastools }
shared_resources:
  - name: ApiConnection
    fields:
      - { name: baseUrl, type: string }
      - name: sslClient
        type: string
        qname: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
        resourceFileExtension: sslClientResource
activities:
  - name: Fetch
    properties:
      - { name: connection, resourceRef: ApiConnection }
      - { name: mode, options: [Fast, Safe] }
      - { name: legacyMode, type: boolean, module_property: false }
```

Every alias is read exactly like its canonical key wherever that key is read: `shownWhen` on a field or property, `display_name` on `palette` or a shared resource, and `app_dir` under `demo` are equivalent to `visibleWhen`, `displayName` and `appDir` respectively, and the canonical spelling wins when both are set. The generated [descriptor reference](DESCRIPTOR-REFERENCE.md) lists each alias next to its canonical key.

## `palette`

| Key | Required | Used for |
|---|---|---|
| `name` | yes | palette IDs, class prefixes, `bw.<name>` activity IDs |
| `package` | yes | Java package and Eclipse bundle IDs |
| `displayName` | no | label in the Studio palette drawer |
| `namespace` | no | EMF package URI and activity schema namespace (defaults to `http://ns.example.com/bw/palette/<name>`) |
| `version` | no | base version (a build timestamp is appended as the qualifier) |
| `provider` | no | bundle/feature vendor |
| `documentation` | no | overview text and external links for the generated HTML user guide (see below) |
| `icon` | no | palette PNG shown in the Studio palette drawer (see [Icons](#icons)) |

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

`name` is lower-cased into activity IDs (`bw.demotools.priceorder`), bundle segments and class prefixes; `package` becomes the Eclipse bundle and Java package; `displayName` is the drawer label; `namespace` is the EMF package URI and the base of each activity XSD namespace; `version` is the bundle version before the build qualifier; `provider` is the vendor shown in Studio and p2 metadata.

### Palette documentation

`documentation` holds text used only by the generated HTML user guide (`palettekit docs`, and the `doc/` folder `build` writes into the palette distribution). It may be given under `palette:` or as a top-level `documentation:` key; if both are given they are merged (the nested `overview` wins, links are combined without duplicates).

```yaml
palette:
  documentation:
    overview: What this palette does, in a paragraph or two.
    links:
      - {label: Project site, url: https://example.com/palette}
```

- `overview` is a string shown on the guide's home page.
- `links` is a list of `{label, url}` mappings; both parts are required strings and `url` must be an `http`/`https` URL with a host. Anything else (relative URLs, other schemes, missing host, unknown keys) fails descriptor loading.

The same pages are also shipped inside Studio as a generated help bundle (`<package>.palette.<name>.help`, a member of the design feature): `generate`/`build` register an Eclipse help TOC plus context help (one context per activity and per shared resource) and the BW context-help plugin that opens the installed palette's `doc/index.html` at the activity's `#cshid=` topic in the BW Help view. No extra descriptor key is needed. The standalone `palettekit docs` output is unchanged.

### Icons

`palette.icon`, an activity's `icon` and a shared resource's `icon` name a PNG (relative to the `palette.yaml` file; an absolute path is kept as-is) that replaces the generated placeholder icon in Studio:

```yaml
palette:
  icon: icons/palette.png        # design bundle: icons/obj16/<palette>_16x16.png, icons/obj32/<palette>_32x32.png
activities:
  - name: PriceOrder
    icon: icons/price-order.png  # model bundle: icons/obj16|obj32|obj48/<palette>_<activity>_<N>x<N>.png
sharedResources:
  - name: ApiConnection
    icon: icons/api-connection.png  # design bundle: icons/obj16/<resource>.png, icons/obj48/<resource>.png
```

- The file is checked when the descriptor loads: it must exist, be a non-empty PNG (the PNG signature is verified, whatever the file name), and be at most 1 MiB. An SVG path is rejected with a clear error - there is no SVG renderer without a new hard dependency. A shared resource's `icon` drives the same 16/48 slots its wizard, editor and property type already reference.
- Any PNG size is accepted: generation derives the 16/32 (48 for activities and shared resources) variants, preserving the aspect ratio and centring the artwork on a transparent square. A slot that already matches the source size is copied unchanged. A 32x32 PNG with a transparent background is recommended (48x48 if the activity's diagram icon must stay crisp).
- Scaling uses Pillow when it is installed. Pillow is optional: without it, generation falls back to a built-in scaler for common 8-bit, non-interlaced PNGs, and only fails (with a message to install Pillow or supply an already correctly sized PNG) for encodings that scaler cannot read, such as interlaced or 16-bit PNGs.
- Without `icon`, generation is unchanged: the placeholder initial-letter icons are generated exactly as before.

## `demo`

| Key | Used for |
|---|---|
| `appDir` | folder with the sample BW application and `.application` project; `palettekit test` reads its `.bwt` tests |

```yaml
demo:
  appDir: bwapp     # sample application next to palette.yaml
```

`build` copies the application into the demo archive under `demo/bw-app/`; `palettekit test` runs the `.bwt` tests found there through the headless engine.

`appDir` is optional when BW is installed: `palettekit test --generate-demo` drives BW's own headless designer (`bwdesign`) to create the module, the `.application` project and the main process with the palette activity, writes sample property values and simple input mappings into the generated `.bwp` (the headless console has no activity-configuration commands), then validates (and optionally exports) the application. No `.bwt` test is created. The generated app goes to `<out>/demo-bwapp` by default; `appDir` is only a read location and is written to only when it is passed explicitly as `--demo-dir` (and `--force` replaces existing content). The palette must already be installed in Studio so the activity type can be resolved.

## `sharedResources[]`

Optional shared resources that activities can bind to. Multiple resources are supported; each generates its own model/design/runtime bundle set with a design and a model feature.

```yaml
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    icon: icons/api-connection.png
    fields:
      - { name: baseUrl, type: string, default: http://localhost:8080 }
      - { name: apiKey, type: password, label: API key }
      - { name: timeout, type: int, default: 30000, optional: true }
```

`name` is the type name activities reference with `resource: ApiConnection`; `displayName` is the editor title; `fields` drive both the EMF model and the generated design UI. `build` generates a model, design and runtime bundle plus a design and a model feature for every shared resource. The optional `icon` PNG (see [Icons](#icons)) replaces the shared resource's 16/48 design icons. A shared resource may also declare `abstract: true` and/or `extends: <Name>`; see [Inheritance](#inheritance).

The generated shared-resource bundles declare the
`com.tibco.bw.sharedresource.model` capability (named `bw.<resource>`), and
Studio adds the matching `Require-Capability` to the module manifest when the
resource is used. A module project assembled by hand - not by Studio - must add
that `Require-Capability` line itself.

### Shared-resource field keys

Every field needs a `name`; `type` defaults to `string`. `label` defaults to the humanized name, `tooltip` is the hover text, `default` seeds the model value and `optional: true` marks it non-required in the model.

#### Labels, sections and order

```yaml
fields:
  - name: baseUrl
    type: string
    label: Base URL
    tooltip: Root URL of the service.
    section: Connection
    priority: 10
```

- `section` groups fields into one form section (default `General`); each section becomes its own generated section class. The exception is a section declared under `customSections`: fields naming it are model attributes only and are bound by your hand-written section class (see [Custom sections](#custom-sections)).
- `priority` (integer) renders higher first within its section; declaration order breaks ties.
- The Studio editor shows one page per shared resource with the sections in field order.

#### Custom sections

`customSections` declares extra form sections whose UI the palette author hand-writes, for controls PaletteKit does not generate (the shared-resource analogue of activity [`customTabs`](#custom-tabs)):

```yaml
sharedResources:
  - name: ApiConnection
    customSections:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }          # label defaults to the name
    fields:
      - { name: baseUrl, type: string, default: http://localhost:8080 }
      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }
      - { name: traceFile, type: string, label: Trace File, section: Diagnostics }
```

- `name` is a Java identifier, unique per shared resource (case-insensitively). `label` defaults to `name`. Malformed entries (not a mapping, missing `name`, unknown keys, empty/non-string `label`) are rejected when the descriptor loads, with the same validation as activity `customTabs`.
- `General` is reserved (it is the generated main section), and a custom section whose class `<Resource><Name>Section` would also be generated - the main section class `<Resource>MainSection`, a scalar section class derived from a field's `section` value, or an array-table section class - is rejected as a clash. A field whose `section` differs only in case from a custom section therefore fails loading instead of silently generating a colliding class.
- A field with `section: <custom section name>` becomes a model attribute only: the EMF attribute (with its default) and the runtime getter exist, but no control is generated in any generated section. Conditional rules (`visibleWhen`/`enabledWhen`/`requiredWhen`) on such a field, or referencing one, are rejected at load time, because there is no generated section to implement them; implement them in your section class instead.
- For each custom section, `palettekit generate` (and `build`) creates `logic/design/<Resource><Section>Section.java` once and never overwrites it. It is a compiling skeleton in package `<palette package>.sharedresource.<resource>.design.sections` extending BW's `AbstractBWSharedResourceSection`, with `getSectionHeaderLabel()` returning the section `label`, an empty `initBindings()` and a `createChildControl` containing a commented example binding the section's first scalar field. Edit it freely; the copy compiled into the design bundle has its `package` line and model-package import kept in sync, like the runtime stubs under `logic/`. The file is copied into the design bundle's `src/` during generation, in the same package as the generated sections, so `palettekit build` compiles it (and the design stubs under `logic/design/` are part of the `palettekit dev` fingerprint).
- Registration follows the generated sections: the generated `<Resource>Page` instantiates each custom section with `addSectionControl(body, new <Resource><Section>Section())` after the generated scalar and table sections, in declaration order. Shared-resource sections are shown through that form page, so they are not registered through `plugin.xml` (the `propertySections` extension is the activity editor's mechanism). For a resource that declares `customSections`, the non-compiled `templates/SRSectionTemplate.java.txt` starter (and its plugin.xml snippet) is no longer written - the stub replaces it; resources without custom sections keep those templates unchanged.
- Hand-written shared-resource sections are verified in Studio on Windows (BW 6.12, kit `01-ui-showcase`).

#### Test connection

`testConnection` adds a design-time "Test Connection" button to the shared-resource editor, for resources (a connection, endpoint, credentials) that can be probed without running a process:

```yaml
sharedResources:
  - name: ApiConnection
    testConnection: true                    # button label defaults to "Test Connection"
    # testConnection: { label: "Ping the API" }
    fields:
      - { name: baseUrl, type: string, default: http://localhost:8080 }
```

- `testConnection` is `true`, `false` (the default when absent), or a mapping with a single optional `label` key (the button text, and the section header). An empty/non-string `label`, unknown keys, or any other shape (a string, a number, a list) is rejected when the descriptor loads. A resource that declares it must also declare at least one field - there is nothing to test without fields.
- Generation adds a `<Resource>TestConnectionSection` to the SR editor, registered last on the generated form page (after the generated scalar/table sections and any `customSections`), so the button sits under the resource's fields. The section holds the push button and a read-only result label next to it. Its class name is reserved: a custom section or a field `section` that would generate `<Resource>TestConnectionSection` is rejected as a clash at load time.
- Clicking the button creates a new instance of your tester (below) and runs it on a background thread - never on the UI thread - with the button disabled while it runs. The section then updates the result label on the UI thread (`Display.asyncExec`): `OK` (plus your message) or `Failed` (plus the message). Anything the tester throws, and a `null` result, become a failure message; nothing propagates into the UI.
- The tester is a user-owned class. `palettekit generate` (and `build`) creates `logic/design/<Resource>ConnectionTester.java` once and never overwrites it; edit it freely. The copy compiled into the SR design bundle (in the generated sections' package, `<palette package>.sharedresource.<resource>.design.sections`) has its `package` line and model import kept in sync, exactly like the custom-section stubs, and the file is part of the `palettekit dev` fingerprint. The contract is one method:

  ```java
  public TestResult test(ApiConnection config) throws Exception { ... }
  ```

  `config` is the resource's typed EMF model object (`getInput()` cast by the generated section), so read the fields through the generated getters (`config.getBaseUrl()`, `config.isEnabled()`, ...) instead of `eGet`. It runs off the UI thread: only read `config`, never modify it, and never touch SWT widgets from the tester. `TestResult` is a tiny generated value class in the same design package (`public final boolean ok`, `public final String message`, plus `isOk()`/`getMessage()`); it is regenerated on every generate/build, so do not edit it. The generated tester stub compiles as-is and returns a failed result (`"Test connection not implemented yet for <Resource>."`) until you implement it.
- The tester is compiled into the **design** bundle only. It must not depend on the runtime bundle (no tester, section or `TestResult` class is generated into the runtime bundle): if the test needs runtime logic, put the code it needs - or an adaptation of it - in the tester itself, in the design bundle.
- `palettekit plan` lists the tester as a hand-written artifact. The button and its result label are verified in Studio on Windows (BW 6.12, kit `01-ui-showcase`).

#### Controls

```yaml
fields:
  - { name: apiKey, type: password }
  - { name: timeout, type: int, validation: { min: 0, max: 60000 } }
  - { name: region, type: string, enum: [us-east-1, eu-west-1] }
  - { name: enabled, type: boolean, default: "true" }
  - { name: headers, type: string, control: keyvalue }
  - { name: trustStore, type: string, control: file }
  - { name: endpoint, type: string, placeholder: "https://host:port" }
  - { name: correlationId, type: string, moduleProperty: false }
```

- `control` is `text`, `password`, `combo`, `checkbox`, `spinner`, `keyvalue` or `file`. The field type picks the widget: boolean -> checkbox, integer types -> spinner, enum string -> read-only combo, text/password -> text (password variant), `keyvalue` -> name/value table editing a JSON object string, `file` -> text field with a **Browse...** button.
- `enum` is a string list rendered as a read-only combo (and as a `ComboViewer` in the EMF model).
- `placeholder` sets the hint text inside an empty text control.
- `moduleProperty` (default `true`) wraps the control with the BW module-property chooser; `false` marks the attribute as a non-module-property and renders a plain control for text, file and enum fields.

#### Conditional rules

```yaml
fields:
  - { name: authMode, type: string, enum: [BASIC, OAUTH] }
  - name: tokenUrl
    type: string
    visibleWhen: { field: authMode, equals: OAUTH }
  - name: retries
    type: int
    enabledWhen: { field: authMode, not_equals: BASIC }
  - name: clientSecret
    type: password
    requiredWhen: { field: authMode, in: [OAUTH] }
```

- `visibleWhen` hides the field (and excludes it from the layout) unless the rule matches.
- `enabledWhen` keeps the field visible but enables/disables it recursively.
- `requiredWhen` appends ` *` to the label while the rule matches.

Rules re-evaluate when the controlling field changes. They can only reference another visible field in the same section: the generated section code only sees its own fields, so a rule pointing at a field in another section (or at a hidden or unknown field) is rejected when the descriptor loads instead of being silently ignored. `notEquals`/`not_equals`, `in`/`inValues`/`values` and `showWhen` are accepted aliases.

The same three rules also apply to activity `properties` (see [Properties](#properties)): a rule there references another property in the same tab (`general` and `advanced` are separate generated sections, so a rule cannot cross tabs), and the controlling property must be a boolean/checkbox, a string with a text control, or a combo/enum string property. Password, spinner, radio, file, directory, datetime, table, activityReference, button and shared-resource-reference properties cannot drive a rule (they can still be rule targets, except that `requiredWhen` is rejected on a button - see [Button](#button) below), and `equals` against a boolean controller must be `"true"` or `"false"`; violations are rejected when the descriptor loads.

#### Validation, read-only and hidden

```yaml
fields:
  - { name: port, type: int, validation: { min: 1, max: 65535 } }
  - name: endpoint
    type: string
    validation: { regex: "^https?://", message: Must start with http:// or https:// }
  - { name: resourceId, type: string, readOnly: true, default: generated-at-create }
  - { name: legacyMode, type: string, hidden: true }
```

- For integer fields `validation.min`/`max` set the spinner bounds; for text fields `regex` is checked live and `message` is shown as the tooltip when the value does not match.
- `readOnly` disables the control, but the value still binds and is saved.
- `hidden` keeps the EMF attribute (it is saved and loaded) but does not render it in the UI.

#### Groups, table columns and value maps

```yaml
fields:
  - { name: scheme, type: string, enum: [HTTP, HTTPS] }
  - name: port
    type: int
    valueMap: { field: scheme, values: { HTTP: 80, HTTPS: 443 } }
  - { name: userName, type: string, group: { name: credentials, label: Credentials, collapsed: true } }
  - { name: password, type: password, group: credentials }
  - name: items
    type: array
    columns:
      - { name: sku, label: SKU, width: 200 }
      - { name: active, label: Active, editor: checkbox }
    fields:
      - { name: sku, type: string }
      - { name: active, type: boolean }
```

- `group` wraps the field in a collapsible Section inside the form section; fields with the same group name share it. A plain string is shorthand for `{name: <string>}`.
- `columns` customizes the table generated for an `array` field with nested `fields`: `name` (required), `label`, `width` and `editor: text|checkbox`.
- `valueMap` listens to `field` and writes the mapped value into this field and its model attribute.

#### Native BW resource references

```yaml
fields:
  - name: sslClient
    type: string
    resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
    resourceFileExtension: sslClientResource
    resourceViewer: resource
```

- `resourceType` is the QName of an external BW shared resource; the UI shows the native BW resource picker bound to that type (`qname` is an alias). It must have the `{namespace}LocalName` shape with a non-empty namespace and local name.
- `resourceFileExtension` is the native file extension the picker filters on (for example `sslClientResource`). It is required when `resourceType` is set and may not be set on its own; it is not guessed from the QName.
- `resourceViewer` is `resource` (default, named-resource viewer) or `identity` (identity-reference viewer).
- At runtime the generated resource gets the picked resource from BW: `get<Field>Reference()` returns a `com.tibco.bw.sharedresource.runtime.ResourceReference` (or `null` while it is unbound), and `getResource()` on it is BW's own object (for an SSL Client, `getIdentityTrust().getSSLContext()`). `optional: true` generates an `OPTIONAL_SINGULAR` BW dependency, so the resource works without a pick; the default (`optional: false`) generates `MANDATORY_SINGULAR`, so BW holds the resource back until the pick is available.

## Inheritance

An activity or a shared resource may declare `abstract: true` and/or `extends: <Name>` to share common definitions across a palette:

```yaml
sharedResources:
  - name: BaseConnection
    abstract: true
    displayName: Base Connection
    fields:
      - { name: host, type: string, default: localhost }
      - { name: timeout, type: int, default: "30000", optional: true }
  - name: ApiConnection
    extends: BaseConnection
    fields:
      - { name: apiKey, type: password, optional: true }

activities:
  - name: BaseCall
    abstract: true
    kind: sync
    resource: ApiConnection
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com" }
    fault:
      - { name: errorCode, type: string, optional: true }
  - name: FetchOrder
    extends: BaseCall
    description: Fetches an order.
    input:
      - { name: orderId, type: string }
```

- `abstract: true` marks a template only: the entry is validated at load time (including properties or fields only a descendant uses) but is **not generated** - no bundles, palette/registration entries, logic stubs, plan or docs pages, and it is not part of the palette. An abstract entry that is never extended is allowed and simply unused; a descriptor whose activities are *all* abstract is an error (at least one non-abstract activity is required, as before). Every other key on an abstract entry is an inheritable template default for its descendants, so there is no separate generated-only key to avoid.
- `extends: <Name>` inherits from another activity or shared resource **of the same kind** in the same palette (inline or loaded with `ref:`; the parent may itself be abstract or concrete, and chains such as A <- B <- C work). Multiple inheritance is not supported: `extends` is a single name (a list is rejected). Inheritance across kinds (an activity extends a shared resource, or vice versa) is rejected, as are unknown parents and inheritance cycles (including an entry extending itself).
- Resolution happens at load time, on the raw entries after `ref:` files are loaded and **before** the rest of descriptor validation, producing ordinary entries: `plan`, `docs`, `generate`, `build` and `test` all operate on the resolved descriptor and abstract entries never reach them. Cross-references are therefore checked after merging - a child property may carry a rule or `valuesFrom` referencing a property only its parent declares, and may use a custom tab only its parent declares.
- Merge rules: `name` is always the child's own. Scalar keys the child does not set are inherited, and a child value overrides the parent's - this covers `description`, `documentation`, `kind`, `schema`, `resource`, `icon`, `runtimeTemplate` and `displayName`. `properties` (including the singular `property` alias), `input`, `output` and `fault` (activities) and `fields` (shared resources) are merged by entry `name`: a child entry overrides the base entry of the same name **in the base entry's position**, then child additions follow in declaration order. `customTabs` and `customSections` are merged by `name` the same way.
- `kind` is the one scalar a child may not contradict: a resolved child's effective kind must equal its parent's effective kind (aliases `signal-in`/`signal_in` count as `signalin`; an omitted kind counts as the `sync` default, so a parent that omits `kind` can only be extended by sync activities - declare the kind on the base explicitly for non-sync templates). Omitting `kind` in the child inherits the parent's kind.
- A concrete activity may not bind directly to an abstract shared resource (`resource: <abstract SR>`, a property `resource:` reference, or a `valuesFrom` resource): the abstract resource is never generated, so extend it with a concrete shared resource and bind that instead. Binding to the concrete child works, including when the binding itself is inherited from an abstract activity.
- Generated names stay unique after expansion through the usual validation: activity and shared-resource names (abstract ones included) must be unique, so two concrete entries that would expand to the same generated class names fail loading.
- `palettekit validate` reports how many concrete activities and shared resources came from inheritance (entries with `extends`); `palettekit plan` shows `extends=<parent>` for them, and the designer UI preserves `abstract`/`extends` in the YAML on save without flattening inherited entries into children.

## `activities[]`

Each activity in the list is registered in the palette's one design bundle, with its own Java package; all activities share the palette's one model bundle and one runtime bundle.

| Key | Required | Used for |
|---|---|---|
| `name` | yes | activity type name (`PriceOrder`), classes and schema element names |
| `abstract` | no | `true` makes the activity a template only: validated at load, never generated (see [Inheritance](#inheritance)) |
| `extends` | no | name of a single parent activity to inherit from (see [Inheritance](#inheritance)) |
| `description` | no | palette tooltip |
| `documentation` | no | longer description shown on the activity's generated-docs page (string) |
| `icon` | no | activity PNG shown on the process canvas and in the palette (see [Icons](#icons)) |
| `kind` | no | `sync` (default), `async`, `starter` (event source) or `signalin` (Signal-In event source; aliases `signal-in` and `signal_in`, normalized to `signalin`) |
| `schema` | no | `inline` (default) or `dynamic` (Input/Output Editor) |
| `resource` | no | shared resource name declared in `sharedResources`; valid for every kind |
| `runtimeTemplate` | no | override the generated runtime class (your own code goes in `logic/`, see [Writing activity logic](ACTIVITY-LOGIC.md)); a template directory, or one of the generic variants `sync`, `async`, `starter`, `signalin`; any other value must be an existing template directory, otherwise loading the descriptor fails |
| `property` / `properties` | no | activity properties shown in the General and Advanced tabs (properties with `tab: <custom tab>` are model-only, see [Custom tabs](#custom-tabs)) |
| `customTabs` | no | extra hand-written property tabs: a list of `{name, label}` where `name` is a Java identifier and `label` defaults to `name` |
| `input` | no | input schema fields (or imported with `inputSchema`, see below) |
| `output` | no | output schema fields (or imported with `outputSchema`) |
| `fault` | no | fault schema fields (or imported with `faultSchema`) |
| `inputSchema` / `outputSchema` / `faultSchema` | no | import the fields from an XSD/WSDL file: `{file, element}` or `{file, message}` (see [Importing XSD / WSDL](#importing-xsd-wsdl)); mutually exclusive with the matching inline list |

```yaml
activities:
  - name: PriceOrder
    description: Prices an order.
    kind: sync
    resource: ApiConnection
```

`name` is the activity type (`bw.demotools.priceorder`) and the prefix of every generated class and XSD element. `resource` binds a shared resource declared above and is available for every kind.

`documentation` is an optional longer description (a string; anything else fails loading). It is used only by the generated HTML user guide, where it appears under the short `description` on the activity's page. `palettekit docs` renders the whole guide from the descriptor: palette overview, installation, getting started, one page per activity (kind, General/Advanced properties, input/output/fault fields, shared-resource binding), one page per shared resource, error codes, log levels and troubleshooting.

### Kinds

```yaml
activities:
  - { name: PriceOrder, kind: sync }         # default
  - { name: SubmitOrder, kind: async }
  - { name: OrderReceived, kind: starter }
  - { name: SignalReceived, kind: signalin }    # aliases: signal-in, signal_in
```

- `sync` generates a typed base class plus the user-owned `PriceOrderSynchronousActivity`; you implement `execute(input)` and return the output. Inside `execute(input)`, `processContext()` (on the generated base) returns the current job's `ProcessContext`, or `null` outside an engine execution - see [Writing activity logic](ACTIVITY-LOGIC.md#the-process-context-sync-and-async-activities).
- `async` generates a user-owned `SubmitOrderAsynchronousActivity` skeleton on the raw BW API (`controller.setDone`); with the default typed template, `processContext()` is likewise available inside `start(input, job)` (same `null`-outside-execution rule).
- `starter` generates a user-owned `OrderReceivedEventSource`: an event source with no input signature that starts a process per event. It has no `processContext()`: a starter runs before any process instance exists (its `eventSourceContext` is available instead; see [Writing activity logic](ACTIVITY-LOGIC.md#the-process-context-sync-and-async-activities)).
- `signalin` generates the same typed event-source runtime as a starter (a user-owned `<Activity>EventSource` with `<Activity>ActivityBase<N> extends EventSource<N>`, typed output and `emit(...)`), with a different design-time registration: its `plugin.xml` activity type is only `type="Signalin"` (no `isEventSource="true"` / `canCreateInstance="true"`, which a starter carries) and the ecore `dkactivityconfig` `activitytype` is `Signal-In` instead of `Process Starter`. The generated demo for a palette with a Signal-In (`palettekit test --generate-demo`) wires the Conversation correlation the engine needs into the `.bwp` — the correlation set declaration, the `Key` property definition and a property alias extracting the constant key from the activity output — so the demo process runs past the Signal-In instead of faulting; the plain `emit(output)` delivery needs no correlation-key argument (see [support-matrix.md](support-matrix.md)).

`palettekit plan` lists the runtime class each activity produces.

### Schema mode

```yaml
activities:
  - name: PriceOrder
    schema: inline      # inline (default) | dynamic
```

- `inline`: the `input`/`output`/`fault` lists below are the schema; no Input/Output Editor tabs are generated.
- `dynamic`: the activity is meant to be shaped at design time in the Input/Output Editor; the selected root element is stored in the activity model as a QName, and `palettekit plan` lists the input/output editor artifacts.

`schema` really does switch the generated design artifacts: `dynamic` generates the Input Editor, Output Editor, schema tree and creation strategy classes and registers the two property tabs in `plugin.xml`; `inline` skips them. The `InputElementQName`/`OutputElementQName` model attributes exist in both modes because the activity signature reads them before falling back to the descriptor XSD. The editor selection is design-time only: the runtime activity must honour a custom element itself; for a `dynamic` activity the selected QName is available to the logic through `activityConfig.getInputElementQName()` / `getOutputElementQName()` (see [Dynamic schema activities](ACTIVITY-LOGIC.md#dynamic-schema-activities)).

### Properties

```yaml
activities:
  - name: PriceOrder
    property: { name: taxRate, label: Tax Rate (%), default: "8.25" }
    properties:
      - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
      - { name: legacyMode, label: Legacy mode, type: boolean, moduleProperty: false }
      - { name: retryCount, label: Retry Count, type: int, control: spinner, default: "3",
          validation: { min: 0, max: 10 }, tab: advanced }
      - { name: mode, label: Mode, enum: [Fast, Safe] }
      - { name: connection, type: resourceref, resource: ApiConnection }
```

- `property` is one field; `properties` is a list. Both accept a mapping or a list.
- `tab: advanced` puts the field in the generated Advanced section instead of General. The Advanced tab - its section class and its `plugin.xml` registration - is generated only when at least one property declares `tab: advanced`; an activity without advanced properties gets no Advanced tab in Studio rather than an empty one (the General tab is always generated). `tab: <name>` with a name declared in the activity's `customTabs` puts the property in the model only (no generated control); your hand-written section for that tab binds it (see [Custom tabs](#custom-tabs)). Any other `tab` value is rejected when the descriptor loads.
- `type` is `string`, `password`, `int`/`integer`, `long`, `short`, `boolean`/`bool`, `double`, `float`, `decimal`, or a resource reference (`resourceref`, `resource`, `sharedresource`).
- `moduleProperty` (default `true`) wraps the control with the native BW module-property binding (the module-property and clear icons next to it). It applies to every scalar control: text, password, combo, checkbox, spinner, file and directory, and to enum radio (rendered as a combo, see below). The `datetime`, `table` and `activityReference` controls cannot be module properties: they default to `moduleProperty: false` and an explicit `moduleProperty: true` is rejected when the descriptor loads. A `button` has no model value at all, so any `moduleProperty` key on it is rejected (see [Button](#button)).
- `control` is `text`, `password`, `combo`, `checkbox`, `radio`, `spinner`, `file`, `directory`, `datetime`, `table`, `activityReference` or `button`; it is inferred when omitted: boolean -> checkbox, `int`/`integer`/`short` -> spinner, `enum`/`valuesFrom` -> combo, `password` -> password, otherwise text (including `long`, which a SWT spinner cannot hold). `button` is never inferred - declare it explicitly.

  | Control | Widget | Type | `moduleProperty` |
  |---|---|---|---|
  | `text` | text box | `string` (any scalar) | yes (default) |
  | `password` | password field | `password`, `string` | yes (default) |
  | `combo` | read-only combo (`enum`/`valuesFrom`) | `string` | yes (default) |
  | `checkbox` | check box | `boolean` | yes (default) |
  | `radio` | radio group over `enum` | `string` | no; `true` renders a combo instead |
  | `spinner` | spinner (`validation.min`/`max`) | `int`/`integer`/`short` | yes (default) |
  | `file` | file picker (text + browse button) | `string` | yes (default) |
  | `directory` | directory picker (text + browse button) | `string` | yes (default) |
  | `datetime` | calendar date + time picker | `string` | no (rejected when `true`) |
  | `table` | editable table of typed rows (`columns`) | `string` (see below) | no (rejected when `true`) |
  | `activityReference` | activity picker (`activityFilter`) | `string` | no (rejected when `true`) |
  | `button` | push button; clicking calls your handler (see below) | none - not a model property | no (any `moduleProperty` key rejected) |

- Spinner and check-box values are stored as strings in the activity model (their EMF attributes are `EString`, so the generated getters return `String`), and the generated section converts them for the editor: the spinner displays an integer selection and the check box a boolean one, with `null`, empty or invalid text read as `0` or `false`.

- `file` and `directory` are string properties edited with BW's native file/directory pickers; the picked path is the model value. `fileExtensions: ["*.json", "*.xml"]` (file control only) sets the file-dialog filter patterns; `fileDialogTitle` (file and directory only) sets the picker dialog title and defaults to the property label. Setting `fileExtensions` on any other control, or `fileDialogTitle` on a non-picker control, is rejected when the descriptor loads, as are `enum`/`valuesFrom` and resource references on picker/datetime properties.
- `datetime` is a string property holding an ISO-8601 `yyyy-MM-dd'T'HH:mm:ss` value (empty means unset) edited with BW's calendar/time field. The field exposes no databinding value property, so the generated section syncs the model value to the widgets and back manually instead of using the binding manager; that is why it cannot be a module property.
- `table` edits a list of typed rows. It requires `columns` (the same column vocabulary as shared-resource tables: `name` required, plus optional `label`, `type`, `width` and `editor: text|checkbox`); `type` defaults to `string` and picks the row attribute type and cell editor (boolean columns get a checkbox editor). Example:

  ```yaml
  - name: headers
    label: Headers
    control: table
    columns:
      - { name: name, label: Name, type: string, width: 200 }
      - { name: value, label: Value, type: string }
      - { name: retries, label: Retries, type: int }
      - { name: enabled, label: Enabled, type: boolean, editor: checkbox }
  ```

  The model stores the rows as a typed containment list (the same pattern shared resources use for array-of-objects fields): the generator adds a `<Activity><Property>Entry` row class to the activity ecore with one typed attribute per column, and activity logic reads the rows through the typed EMF accessors - `activityConfig.getHeaders()` returns the row list and each row exposes `getName()`/`getRetries()`/`isEnabled()` etc., so logic never parses a string. The property `type` must be `string` (or omitted); `enum`, `valuesFrom`, `resource`/`resourceType` and a `default` are rejected, as is `columns` on any other control. Rows start empty.
- `activityReference` picks another activity in the same process; the model value is the referenced activity's name (a plain string attribute, so `activityConfig.get<Property>()` returns it at runtime). `activityFilter: [Timer, Invoke]` optionally restricts the picker to activities of those type names (generated `IFilter` compares the candidate activity's EMF type name); omit it or leave it empty to accept every activity. `activityFilter` on any other control, and `enum`/`valuesFrom`/`resource` references on an `activityReference` property, are rejected when the descriptor loads.
- `button` renders a push button that runs your own design-time code when clicked - for example a connection test or a "fetch defaults" helper next to the fields it acts on. It is not a model property: see [Button](#button) below.


- `validation: { min, max }` sets the bounds of a spinner.
- `enum`/`options` supply static combo or radio values.
- `valuesFrom` fills a combo at design time from another activity property or from a shared-resource field:
  `valuesFrom: { property: operations }` or
  `valuesFrom: { resource: GraphQLClient, field: operations }`.
  `field` may be a dotted path into a nested object (`advanced.operations`);
  nested object fields are flattened in the shared-resource model, so the path
  resolves to the flattened EMF attribute (`advancedOperations`).
  The referenced property must be declared in the same activity; the resource and its field path must be declared in `sharedResources`. A scalar field (or a collection) is read; string values are split on commas, semicolons and newlines. The combo keeps its current value selected, is repopulated when the section is refreshed, and watches the source property (or the shared-resource reference) in the activity model so picking a different resource updates the list immediately.
- `resource`/`resourceRef` binds the property to a declared shared resource; `resourceType` references an external BW resource QName. An explicit control (`combo`, `spinner`, ...) always wins over the activity-level `resource` shorthand.
- `visibleWhen`/`enabledWhen`/`requiredWhen` (and their `visible_when`/`showWhen`/`show_when`/`enabled_when`/`required_when` aliases) are generated on properties too, with the same `field`/`equals`/`notEquals`/`in` shape as shared-resource fields: for example, `username` and `password` can be shown only when `authType` equals `BASIC`. `visibleWhen` hides the property's whole row, `enabledWhen` enables or disables it recursively and `requiredWhen` appends ` *` to its label. A rule must reference another property in the same tab (`tab: general` vs `tab: advanced` never cross); the controlling property must be a boolean/checkbox, a string with a text control or a combo/enum string property (password, spinner, radio, file, directory, datetime, table, activityReference, button and resource-reference controllers are rejected at load time, though picker/datetime/table/activityReference properties and buttons can be rule targets - `visibleWhen`/`enabledWhen` only, never `requiredWhen`, on a button), and `equals` against a boolean controller must be `"true"` or `"false"`.

#### Button

```yaml
- name: testConnection
  label: Test Connection
  control: button
  tooltip: Checks the endpoint now.
  visibleWhen: { field: useExtras, equals: true }
```

- Only `name`, `label`, `tooltip`, `tab`, `visibleWhen` and `enabledWhen` may be declared with `control: button`. Every other key - `type`, `default`, `moduleProperty`, `enum`/`options`, `valuesFrom`, `resource`/`resourceType`, `validation`, `requiredWhen`, `columns`, `activityFilter`, `fileExtensions`, `fileDialogTitle` or any unknown key - is rejected when the descriptor loads. `tab` must be `general` (default) or `advanced`; a button on a custom tab is rejected because custom-tab properties are model attributes only.
- `label` is the button text (it defaults to the property `name` when omitted) and `tooltip` is the hover text; there is no separate label control next to the button. Because there is no label to mark, `requiredWhen` is rejected, but `visibleWhen`/`enabledWhen` work as on every other property: they show or hide (and enable or disable) the button's whole row. A button cannot drive a rule and cannot feed a `valuesFrom` combo - it has no value to read.
- There is no EMF feature, getter, setter, default or validator entry for a button: it never appears in the activity model, the runtime property getters, the model helper defaults or a generated demo application.
- Clicking the button calls a handler class you own. `palettekit generate` (and `build`) creates `logic/design/<Activity><PropertyCap>ButtonHandler.java` once - for the example above, `logic/design/RunShowcaseTestConnectionButtonHandler.java` on the `RunShowcase` activity - and never overwrites it; the copy compiled into the design bundle has its `package` line (and model import) kept in sync, exactly like the custom-tab section stubs. The generated stub compiles as-is, shows a commented example setting another property, and is copied into the design bundle's `src/` during generation, so `palettekit build` compiles it (the `logic/design/` handlers are part of the `palettekit dev` fingerprint).
- The handler contract is one method:

  ```java
  public void onClick(org.eclipse.swt.widgets.Shell shell, RunShowcase model) { ... }
  ```

  `shell` is the clicked button's shell (the parent for dialogs such as `MessageDialog`), and `model` is the activity EMF object - `getInput()` cast to the activity type by the generated section - so the handler can read or modify the activity's other properties. A new handler instance is created per click and `onClick` runs on the UI thread; do not retain the shell or the model beyond the call.
- Transactional edits: the generated section invokes `onClick` inside an `org.eclipse.emf.transaction.RecordingCommand` on the section's transactional editing domain (`AbstractBWTransactionalSection.getEditingDomain()`, when one is available; it falls back to a direct call without a workbench editing domain). Plain setters on `model` inside `onClick` are therefore recorded as one undoable command and mark the process dirty - there is no need (and no safe way) to open a second transaction from the handler. The whole `onClick` call runs while that command executes, on the UI thread: keep it simple, do not touch the model from background threads, and note that even a dialog shown from `onClick` (as the ui-showcase example does) opens while the command is executing.
- `palettekit plan` lists each button's handler as a hand-written artifact. The button control is verified in Studio on Windows (BW 6.12, kit `01-ui-showcase`).

### Custom tabs

`customTabs` declares extra property tabs whose UI the palette author hand-writes, for controls PaletteKit does not generate:

```yaml
activities:
  - name: FetchReport
    customTabs:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }          # label defaults to the name
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com/reports" }
      - { name: debugLevel, label: Debug Level, default: INFO, tab: Diagnostics }
      - { name: traceFile, label: Trace File, tab: Diagnostics }
```

- `name` is a Java identifier, unique per activity (case-insensitively). `General`, `Advanced`, `Input` and `Output` are reserved (those tabs are generated) and are rejected, as are duplicates, malformed names, unknown keys and empty/non-string labels.
- A property with `tab: <custom tab name>` becomes a model attribute only: the EMF attribute (with its default) and the typed `activityConfig.getX()` getter exist, but no control is generated in the General/Advanced sections. Conditional rules (`visibleWhen`/`enabledWhen`/`requiredWhen`) on such a property are rejected at load time, because there is no generated section to implement them; implement them in your section class instead.
- For each custom tab, `palettekit generate` (and `build`) creates `logic/design/<Activity><TabName>Section.java` once and never overwrites it. It is a compiling skeleton in package `<package>.palette.<name>.design.<activity>` extending `AbstractBWTransactionalSection`, with `getModelClass`, an empty `initBindings` and a `doCreateControl` that creates a two-column composite with a commented example binding the tab's first property. Edit it freely; the copy compiled into the design bundle has its `package` line kept in sync, like the runtime stubs under `logic/`. The file is copied into the design bundle's `src/` during generation, so `palettekit build` compiles it (and the design stubs under `logic/design/` are part of the `palettekit dev` fingerprint).
- Each custom tab is registered in the design `plugin.xml` after General (and after Advanced, when that tab is generated), in declaration order, as a `propertySection` whose `tab` id is `bw.<palette>.<activity>.<tab name lower-cased>`; a matching `propertyTab` entry carries the tab `label` (resolved through `plugin.properties`). Activities without custom tabs generate an unchanged `plugin.xml`.
- `palettekit plan` (text and `--json`) and the generated HTML documentation list the custom tabs. Rendering of hand-written tabs in Studio is not verified.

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

The generator turns each non-empty list into a `PriceOrderInput`, `PriceOrderOutput` or `PriceOrderFault` global element in `<namespace>/PriceOrder`:

- `object` becomes an inline `complexType/sequence`
- `array` becomes a container element with a repeating `itemName` child
- `enum` becomes an inline `simpleType/restriction`
- `optional` becomes `minOccurs="0"`
- scalar types map to `xsd:string`, `xsd:int`, `xsd:long`, `xsd:boolean`, `xsd:decimal`, `xsd:date`, `xsd:dateTime`, ... (`password` and `file` render as `xsd:string`)

For `sync` activities the same fields become the typed `Input`/`Output` Java classes used by your `execute()` method; an exception you throw becomes a fault carrying its message.

### Importing XSD / WSDL

Instead of declaring a field list inline, an activity can import one from an existing schema file next to `palette.yaml`:

```yaml
activities:
  - name: GetOrder
    kind: sync
    inputSchema: { file: schemas/orders.xsd, element: OrderRequest }
    outputSchema: { file: schemas/orders.xsd, element: OrderResponse }
    faultSchema: { file: schemas/orders.xsd, element: OrderFault }
  - name: LookupOrder
    kind: sync
    inputSchema: { file: schemas/service.wsdl, message: GetOrder }
    outputSchema: { file: schemas/service.wsdl, element: GetOrderResponse }
```

- `file` is required; paths are relative to the `palette.yaml` file (an absolute path is kept as-is). Exactly one of `element` (a global element name) or `message` (a WSDL message name) is required; unknown keys, empty or non-string values and a missing file all fail descriptor loading.
- For an XSD file, `element` selects the global element whose complex type becomes the field list. For a WSDL file, `element` selects a global element of the inline `types` schemas, and `message` selects the message whose single element-typed part names the root element. A type-typed or multi-part message cannot be selected (use `element:` instead), and `message` on an XSD file is rejected.
- `input` and `inputSchema` (and their `output`/`fault` siblings) are mutually exclusive: declaring both fails loading with a clear error.
- The schema is converted into the inline field model at load time, so `validate`, `plan`, generation and the typed beans behave exactly as if the fields had been written inline (same name/reserved-word validation, same ordering). The designer UI keeps the `*Schema` key untouched when saving - the imported fields are shown read-only and are never inlined into the YAML; edit the schema file to change them.

Supported constructs:

- `xs:sequence` and `xs:all` particles (including nested sequences), named and anonymous complex types, and elements referencing a global element with `ref`.
- `minOccurs="0"` becomes `optional: true`; `maxOccurs` above 1 or `unbounded` becomes an `array`. Note the inline model wraps a repeating element in a container: an imported repeating `<item>` element becomes a container field whose items carry the same name, so the generated XSD/beans nest it once (`<item><item maxOccurs="unbounded">...`). A wrapper element in the source (a container holding a repeating child) maps to an `object` holding an `array`, exactly like the inline spelling.
- Built-in scalar types map to the descriptor scalars: `string` and its family (`normalizedString`, `token`, `QName`, `ID`, ...) to `string`; `int`/`integer` (and the other sized integer types, approximately) to `int`/`long`/`short`; `decimal`, `float`, `double`, `boolean`; `date` to `date`, `dateTime` to `datetime`, `time` to `time`, `anyURI` to `anyuri`; `base64Binary`/`hexBinary` to `string`.
- `xs:simpleType` restrictions resolve to their base scalar type; `xs:enumeration` facets become the field `enum` list (string-based types only - enumerations on a numeric base are rejected). Other restriction facets (`pattern`, lengths, ranges) have no inline representation and are ignored.
- `xs:include` and `xs:import` of **local** files (relative to the including file) are followed. Remote `schemaLocation`s (http/https) are not fetched; a type that only exists in a remote import fails with an unresolved-type error naming the file and element.

The root element must have a complex type. Constructs with no inline representation raise a `ValueError` at load time naming the schema file, the element and the construct: attributes on complex types (`xs:attribute`, `xs:attributeGroup`, `xs:anyAttribute`), `xs:choice`, `xs:any`, substitution groups, mixed content, recursive types, derived content (`xs:complexContent`/`xs:simpleContent`), `xs:group` references, repeating particles, abstract elements, and unknown built-in or named types. Element names are validated like inline field names (for example a hyphenated name fails, with the schema file in the message).

## Current limits

- `schemaVersion: 1` is the only supported descriptor version.
- Conditional rules (`visibleWhen`, `enabledWhen`, `requiredWhen`) are generated
  for shared-resource fields and for activity properties; a rule cannot
  reference a field in another section (or a property in another tab).
- Activity property controls are text, password, combo, checkbox, radio,
  spinner, file, directory, datetime, table, activityReference and button. `radio`
  defaults to `moduleProperty: false`; if you explicitly set
  `moduleProperty: true` it is rendered as a combo because BW has no
  module-property radio primitive. `datetime`, `table` and
  `activityReference` cannot be module properties (an explicit
  `moduleProperty: true` is rejected at load time) because BW's calendar/time
  field has no databinding value property and the table/activity-reference
  fields are bound manually; a datetime value is synced manually, so a rule
  target's row still works but the widget always shows a concrete date/time
  even while the model value is empty. A `button` holds no value at all:
  any key beyond `name`/`label`/`tooltip`/`tab`/`visibleWhen`/`enabledWhen`
  (including `moduleProperty`, `default` and `requiredWhen`) is rejected at
  load time, and clicking it calls your user-owned
  `logic/design/<Activity><Property>ButtonHandler.java` (see
  [Button](#button)). The button control is verified in Studio on Windows
  (BW 6.12, kit `01-ui-showcase`). File/directory picker, datetime, table and
  activity-reference widgets are generated, but their rendering in Studio
  (and, for tables, the runtime persistence round-trip of the row list) is not
  verified. Shared-resource fields additionally support the key/value table
  control.
- `valuesFrom` reads a shared-resource field with
  `BWResourceUtil.getSharedResourceEObject`; a dotted path resolves through
  nested object fields to their flattened EMF attribute. It lists scalars (or a
  collection of scalars); an object-valued field renders its `toString`. The
  combo refreshes when the section refreshes and when the source property or
  shared-resource reference changes in the activity model; edits to a shared
  resource's own field values are picked up on the next section refresh, not
  live while its editor is open.
- The Input/Output Editor selection is design-time only: the runtime activity
  must honour a custom element itself.
- Runtime Java logic comes from templates; the schema, wiring and project layout
  are generated.

Platform, packaging and validation limits are in
[support-matrix.md](support-matrix.md); anything not listed as supported there
is not supported.
