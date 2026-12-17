# UI Showcase

In this guide you build a small palette that exists for one reason: to show
every property control PaletteKit can generate. You will create a shared
resource whose editor contains text, password, combo, checkbox, spinner,
file picker, key/value and table controls, conditional rules, validation,
native BW resource pickers, a hand-written custom section and a push button,
plus an activity with file, directory, datetime, table, activity-reference
and button properties. At the end you install the palette, open it in
BusinessWorks Studio, create the shared resource, and see each control work.

## Use case

A team in a bank is building a connector palette for an internal HTTP
service. The connection (endpoint, port, TLS settings, token, retry count)
is the same in every process, so it belongs in a *shared resource*: a
reusable configuration object that lives in a BW project and is created
once. Each process step that calls the service is a `RunShowcase`-style
activity bound to that resource, and it needs its own per-call settings
(config file, working directory, start time, headers, a test button).
This example is the catalogue you copy from when you design such a
connector: every field below is a decision you will make again, with the
control that fits it.

## What you will learn

- Palette identity and PNG icons for the palette drawer and the activity:
  [Icons](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#icons).
- Shared-resource fields: sections, ordering, groups, validation,
  read-only and hidden fields, placeholders and value maps:
  [Shared-resource field keys](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#shared-resource-field-keys).
- Conditional rules `visibleWhen` / `enabledWhen` / `requiredWhen`:
  [Conditional rules](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#conditional-rules).
- Native BW resource viewers (`resourceType`, `resourceViewer: resource`
  and `identity`): [Native BW resource references](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#native-bw-resource-references).
- Hand-written shared-resource sections (`customSections`):
  [Custom sections](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#custom-sections).
- A design-time **Test Connection** button on a shared resource
  (`testConnection: true`):
  [Test connection](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#test-connection).
- Activity property controls (text, password, combo, checkbox, radio,
  spinner, file, directory, datetime, table, activityReference, button):
  [Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties).
- The `button` control and its design-time click handler:
  [Button](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#button).
- Typed table rows read from activity logic:
  [table property](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
  and [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/).

## Before you start

You need:

- TIBCO BusinessWorks 6 (the palette was verified with BW 6.13; 6.12 works
  the same way) and BusinessWorks Studio, for `build`, `install` and the
  Studio steps. `validate`, `plan` and `generate` work without BW.
- Python 3.10 or newer, and this repository checked out.
- `BW_HOME` pointing at your BW 6 installation (the folder that contains
  `bw/<version>` and `studio/`).

Set `BW_HOME` in your shell before you run any command:

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.13"     # your BW 6.13 installation
    ```

=== "Windows (Git Bash)"

    ```bash
    export BW_HOME="C:/tibco/bw6/6.13"
    ```

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.13
    ```

In PowerShell, use `"$env:BW_HOME"` wherever the commands below say
`"$BW_HOME"`. Estimate about 45 minutes for the whole guide, most of it
waiting for the build and for Studio to restart.

Words used below: a **palette** is the installable plugin Studio shows as a
drawer label; an **activity** is one draggable step in a process; a
**shared resource** is a reusable configuration object (here:
`ShowcaseClient`) created in a BW project and bound to activities; a
**module property** is a BW value that can be set per module instead of
hard-coded in the process; a **process** is the BW flow you design in
Studio; an **application** is the deployable `.application` project that
contains modules (processes and shared resources).

## The files in this example

```text
examples/ui-showcase/
  palette.yaml            the descriptor - you edit this
  README.md               this guide
  icons/
    palette.png           palette drawer icon (you replace it)
    activity.png          RunShowcase canvas/palette icon (you replace it)
  logic/
    RunShowcaseSynchronousActivity.java
                          your runtime logic - you edit this
    design/
      RunShowcaseTestConnectionButtonHandler.java
                          your design-time button handler - you edit this
      ShowcaseClientDiagnosticsSection.java
                          your hand-written Diagnostics section - you edit this
      ShowcaseClientConnectionTester.java
                          your design-time connection check - you edit this
  build/                  generated output - created by generate/build,
                          safe to delete at any time
```

The descriptor is
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/palette.yaml)
and the three Java files are
[`logic/RunShowcaseSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/RunShowcaseSynchronousActivity.java),
[`logic/design/RunShowcaseTestConnectionButtonHandler.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/design/RunShowcaseTestConnectionButtonHandler.java)
and
[`logic/design/ShowcaseClientDiagnosticsSection.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/design/ShowcaseClientDiagnosticsSection.java).
PaletteKit creates a missing file under `logic/` once and never overwrites
it; everything under `build/` is regenerated on every build.

## Step 1 - Understand the descriptor

Open
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/palette.yaml).
Follow it top to bottom.

### Palette identity and icons

```yaml
palette:
  name: UIShowcase
  displayName: UI Showcase
  package: com.acme.bw.uishowcase
  namespace: http://ns.acme.com/bw/palette/uishowcase
  version: 1.0.0
  provider: ACME Corp
  icon: icons/palette.png
```

- `name` (`UIShowcase`) drives the activity ID (`bw.uishowcase.runshowcase`),
  bundle names and class prefixes.
- `displayName` (`UI Showcase`) is the drawer label you will expand in
  Studio's palette view.
- `package` becomes the Java package and Eclipse bundle IDs
  (`com.acme.bw.uishowcase...`).
- `namespace` is the EMF package URI and the base of each activity's XSD
  (schema) namespace.
- `version` and `provider` end up in bundle/feature metadata; a build
  timestamp qualifier is appended to the version.
- `icon` is a PNG (relative to `palette.yaml`, at most 1 MiB, PNG signature
  checked) that replaces the generated placeholder in the drawer. Any size
  works; a 32x32 PNG with a transparent background is recommended. The
  activity below has its own `icon: icons/activity.png` for the canvas and
  palette entry. See
  [Icons](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#icons).

### The shared resource: sections, ordering and rules (Connection)

```yaml
sharedResources:
  - name: ShowcaseClient
    displayName: UI Showcase Client
    customSections:
      - { name: Diagnostics, label: Diagnostics }
    fields:
      # Connection
      - name: scheme
        type: string
        label: Scheme
        default: HTTPS
        enum: [HTTP, HTTPS]
        section: Connection
        priority: 100
        tooltip: Changing the scheme updates the port through valueMap.
      - name: endpoint
        type: string
        label: Endpoint
        default: https://api.example.com
        placeholder: https://api.example.com
        section: Connection
        priority: 90
        validation: { regex: "^https?://", message: "Endpoint must start with http:// or https://" }
      - name: port
        type: int
        label: Port
        default: "443"
        section: Connection
        priority: 80
        validation: { min: 1, max: 65535 }
        valueMap: { field: scheme, values: { HTTP: 8080, HTTPS: 443 } }
      - { name: region, type: string, label: Region, default: us-east-1, section: Connection, priority: 70, readOnly: true, tooltip: "Populated from the environment and not editable." }
      - name: mode
        type: string
        label: Mode
        default: NONE
        enum: [NONE, TOKEN]
        section: Connection
        priority: 60
      - name: token
        type: password
        label: Token
        section: Connection
        priority: 50
        visibleWhen: { field: mode, equals: TOKEN }
        requiredWhen: { field: mode, equals: TOKEN }
      - name: manualHint
        type: string
        label: Manual Hint
        section: Connection
        priority: 45
        placeholder: Shown for every mode except NONE
        visibleWhen: { field: mode, notEquals: NONE }
      - { name: headers, type: string, label: Default Headers, control: keyvalue, section: Connection, priority: 40, tooltip: "Name/value pairs, stored as JSON." }
      - name: notes
        type: string
        label: Notes
        section: Connection
        priority: 30
        placeholder: Only editable in TOKEN mode
        enabledWhen: { field: mode, equals: TOKEN }
      - { name: retries, type: int, label: Retries, control: spinner, default: "3", section: Connection, priority: 20 }
      - { name: certificate, type: string, label: Certificate File, control: file, optional: true, section: Connection, priority: 10 }
      - { name: legacyHost, type: string, label: Legacy Host, default: "old.example.com", section: Connection, hidden: true }
      - { name: tenant, type: string, label: Tenant, default: default, section: Connection, moduleProperty: false }
```

What each key produces in the **UI Showcase Client** editor:

- `name` is the field/attribute name activities and runtime code use;
  `displayName` is the editor title above the form.
- `testConnection: true` adds a **Test Connection** button and a result
  label to the resource editor. Clicking it runs your own
  `ShowcaseClientConnectionTester` (explained in Step 4) on the values the
  user typed. You can also write `testConnection: { label: "Check endpoint" }`
  to change the button text.
- `customSections` declares the hand-written **Diagnostics** section
  (explained below). Saying so here is what makes the two Diagnostics
  fields model-only instead of generated controls.
- `label` is the caption next to the control (defaults to a humanized
  `name`); `tooltip` is the hover text.
- `section` puts the field on its own form section (`Connection`, `TLS`,
  `Advanced`, `Diagnostics`); the editor shows one page with one block per
  section, in field order.
- `priority` orders fields inside a section, higher first (Scheme at 100
  is first, Certificate File at 10 is near the bottom, regardless of the
  order you declare them).
- `default` seeds the value a newly created resource starts with
  (`HTTPS`, `443`, `us-east-1`, `NONE`, `3`, `default`).
- `enum` on a string field renders a read-only combo (`Scheme`, `Mode`).
- `placeholder` is hint text inside an empty text box (`Endpoint`,
  `Manual Hint`, `Notes`). It is not a value.
- `validation: { regex, message }` on a text field checks the value live
  and shows `message` as the tooltip when it does not match (`Endpoint`
  must start with `http://` or `https://`).
- `validation: { min, max }` on an integer field sets the spinner bounds
  (`Port` is 1-65535).
- `valueMap: { field: scheme, values: { HTTP: 8080, HTTPS: 443 } }` means:
  when `scheme` changes, write the mapped value into `port`. Try it in
  Step 7 - the port jumps between 443 and 8080 on its own.
- `readOnly: true` disables the control but still saves the value
  (`Region` is populated from the environment, not edited by hand).
- Rules (`visibleWhen`, `enabledWhen`, `requiredWhen`) react to another
  field in the same section. The `mode` field controls three fields at
  once: `token` (password) appears *and* gains a ` *` label only in
  `TOKEN` mode; `manualHint` appears whenever mode is not `NONE`;
  `notes` stays visible but is only editable in `TOKEN` mode. A field can
  carry several rules; they all apply.
- `control: keyvalue` edits a JSON object string as a name/value table
  (`Default Headers`).
- `control: spinner` forces a spinner for the integer `retries` (an `int`
  field gets one by inference anyway; explicit is clearer in a catalogue).
- `control: file` gives a text field plus a **Browse...** button
  (`Certificate File`, a trust-store/key-store path).
- `hidden: true` keeps the `legacyHost` attribute in the model (saved and
  loaded) but renders no control - the field simply is not there.
- `moduleProperty: false` (`tenant`) removes the BW module-property marker
  from the control; the default is `true`, which lets the value come from a
  module property instead of the resource instance.

### TLS: native BW resource viewers

```yaml
      # TLS
      - { name: useTls, type: boolean, label: Use TLS, default: "true", section: TLS }
      - name: sslClient
        type: string
        label: SSL Client
        optional: true
        section: TLS
        resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
        resourceFileExtension: sslClientResource
        visibleWhen: { field: useTls, equals: true }
      - name: identityProvider
        type: string
        label: Identity Provider
        optional: true
        section: TLS
        resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration"
        resourceFileExtension: userIdResource
        resourceViewer: identity
```

- `useTls` is a boolean, so it renders as a checkbox. It controls the SSL
  Client picker with `visibleWhen: { field: useTls, equals: true }`.
- `resourceType` is the QName (`{namespace}LocalName`) of a native BW
  shared resource, and `resourceFileExtension` is the file extension the
  native picker filters on. Together they show BW's own resource picker
  instead of a text box. `optional: true` lets the resource be unbound;
  by default the dependency is mandatory and BW holds the resource back
  until a pick exists.
- `resourceViewer: identity` switches the picker to BW's identity
  viewer (an Identity Provider) instead of the named-resource viewer. At
  runtime `getSslClientReference()` / `getIdentityProviderReference()` on
  the resource return a `ResourceReference`; `getResource()` on it is BW's
  own object (the SSL context comes from the SSL Client's identity/trust).

### Diagnostics: your hand-written section

```yaml
      # Diagnostics: declared under customSections above
      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }
      - { name: traceFile, type: string, label: Trace File, section: Diagnostics }
```

Because `Diagnostics` is declared under `customSections`, these two
fields become model attributes only: the EMF attribute, the default
(`INFO`) and the runtime getter exist, but PaletteKit generates **no**
control for them. Your hand-written section class binds them (Step 4),
and conditional rules on them are rejected at load time - implement any
rule in your section instead.

### Advanced: collapsible groups and a typed table

```yaml
      # Advanced
      - { name: auditPath, type: string, label: Audit Path, section: Advanced, group: { name: audit, label: Audit Trail, collapsed: true } }
      - { name: auditUser, type: string, label: Audit User, section: Advanced, group: { name: audit, label: Audit Trail, collapsed: true } }
      - name: tags
        type: array
        itemName: tag
        label: Tags
        section: Advanced
        columns:
          - { name: tagName, label: Tag, width: 220 }
          - { name: enabled, label: Enabled, editor: checkbox, width: 80 }
        fields:
          - { name: tagName, type: string }
          - { name: enabled, type: boolean, default: "true" }
```

- `group: { name: audit, label: Audit Trail, collapsed: true }` wraps the
  fields sharing the group name in a collapsible block that starts
  collapsed. A plain string (`group: audit`) is shorthand.
- `tags` is an `array` field with nested `fields`, edited as a table.
  `columns` sets the column caption, width and cell editor
  (`editor: checkbox` for the boolean column); `itemName` is the repeating
  element name in the model.

### The activity and its properties

```yaml
activities:
  - name: RunShowcase
    icon: icons/activity.png
    description: Opens the UI Showcase Client shared resource.
    kind: sync
    schema: inline
    resource: ShowcaseClient
    properties:
      - { name: showcaseClient, label: Showcase Client, moduleProperty: true }
      - name: configFile
        label: Config File
        type: string
        control: file
        fileExtensions: ["*.json", "*.xml"]
        fileDialogTitle: Choose configuration file
        tooltip: JSON or XML configuration file.
      - { name: workDir, label: Working Directory, control: directory, fileDialogTitle: Choose working directory, tooltip: "Directory the run writes output to." }
      - { name: runAt, label: Run At, type: string, control: datetime, default: "2026-01-01T09:00:00", tooltip: "When the run starts (ISO-8601)." }
      - name: headers
        label: Headers
        control: table
        tooltip: "HTTP headers sent with the call (typed rows)."
        columns:
          - { name: name, label: Name, type: string, width: 200 }
          - { name: value, label: Value, type: string }
          - { name: retries, label: Retries, type: int }
          - { name: enabled, label: Enabled, type: boolean, editor: checkbox }
      - { name: targetActivity, label: Target Activity, control: activityReference, activityFilter: [Timer, Invoke], tooltip: "Activity this run signals (name stored)." }
      - name: testConnection
        label: Test Connection
        control: button
        tooltip: "Shows a dialog confirming the button handler runs."
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
```

- `name: RunShowcase`, `icon` and `description` (the palette tooltip) are
  the activity's identity in Studio.
- `kind: sync` means the activity runs to completion when called and
  returns its output; `schema: inline` means the `input`/`output` lists
  below *are* the schema (no Input/Output Editor tabs are generated).
  `input` is what the process passes in (`request`); `output` is what the
  activity returns (`response`). No `fault` fields are declared, so any
  exception thrown by the logic becomes a plain fault carrying its
  message.
- `resource: ShowcaseClient` binds the activity to the shared resource
  above, and the first property, `showcaseClient`, is the General-tab
  picker that selects the configured instance. BW injects that instance
  into your logic (Step 4).
- The remaining properties are the activity-side controls, one per key:
  `control: file` with a dialog filter (`fileExtensions`) and title;
  `control: directory` for a folder picker; `control: datetime` holding an
  ISO-8601 `yyyy-MM-dd'T'HH:mm:ss` string (empty means unset);
  `control: table` with typed columns (the rows are read in logic as
  `activityConfig.getHeaders()`); `control: activityReference` picking
  another activity in the same process, restricted by `activityFilter` to
  `Timer` and `Invoke` type names (the stored value is the activity
  *name*); and `control: button`, which is not a model property at all -
  clicking **Test Connection** calls your handler class (Step 4).
- None of these properties declares `tab: advanced`, so this activity has
  only the General tab (plus the properties Studio always shows). The
  Advanced tab is generated only when at least one property asks for it.

### Every control, and when to use it

| Control | Used here by | Widget | When to use it |
|---|---|---|---|
| `text` (inferred) | Endpoint, Manual Hint, Notes, Tenant, Legacy Host | text box, optionally with module-property marker | free-text values: URLs, names, hints |
| `password` | Token (`type: password`) | masked text box | secrets; decrypted for logic at runtime - never print it |
| `combo` (from `enum`) | Scheme, Mode | read-only combo | a fixed list of values the user must not invent |
| `checkbox` (from `type: boolean`) | Use TLS | check box | on/off settings |
| `radio` | *not used in this example* | radio group over `enum` | 2-4 mutually exclusive options you want visible at once; defaults to `moduleProperty: false` (with `moduleProperty: true` it renders as a combo, because BW has no module-property radio) |
| `spinner` | Retries; Port by inference from `type: int` | number spinner, bounded by `validation.min/max` | counts, ports, timeouts - numbers with a sane range |
| `keyvalue` (shared resources only) | Default Headers | name/value table editing a JSON object string | default request headers or parameters |
| `file` | Certificate File (resource), Config File (activity) | text box + Browse button; activity side also takes `fileExtensions` / `fileDialogTitle` | a path to an existing file (certificates, config) |
| `directory` (activity only) | Working Directory | text box + Browse button | a folder the run writes to |
| `datetime` (activity only) | Run At | calendar + time picker, ISO-8601 string | a scheduled/start moment; empty means unset |
| `table` (activity) | Headers | editable table of typed rows (`columns` with `type` and cell `editor`) | per-instance lists read in logic as typed rows, never parsed strings |
| array table (`columns` + nested `fields`, shared resources) | Tags | table with text/checkbox cell editors | repeating configuration inside a resource |
| `activityReference` | Target Activity | activity picker, optionally filtered (`activityFilter`) | "which other step does this relate to", stored as a name |
| `button` | Test Connection | push button, no model value | design-time actions next to the fields they act on: test a connection, fetch defaults |
| resource picker (`resourceType` + `resourceViewer`) | SSL Client, Identity Provider | BW's native resource chooser | referencing a native BW resource instead of copying its settings |

## Step 2 - Validate and plan

Run everything from the repository root:

```bash
python bin/palettekit validate -d examples/ui-showcase/palette.yaml
python bin/palettekit plan -d examples/ui-showcase/palette.yaml
```

Real output (trimmed only in that paths are generic):

```text
[palettekit] VALID: UIShowcase 1.0.0 (1 activities, 1 shared resources)
```

```text
UI Showcase 1.0.0
  package   com.acme.bw.uishowcase
  namespace http://ns.acme.com/bw/palette/uishowcase
  provider  ACME Corp

Activities (1):
  RunShowcase        sync     schema=inline   resource=ShowcaseClient   in=1  out=1  fault=0

Shared resources (1):
  ShowcaseClient     UI Showcase Client (21 fields)

Generated bundles:
  design plugin + feature per activity, one model and one runtime plugin + feature (6 Eclipse projects)

Per activity:
  RunShowcase: signature, palette entry, SCR component, SyncActivity, button "Test Connection" handler (hand-written)

Shared resources:
  - ShowcaseClient: UI Showcase Client (21 fields) [model/design/runtime + features]
```

Read the plan before you generate: one sync activity bound to one shared
resource with 21 fields, `in=1 out=1 fault=0`, 6 Eclipse projects for the
palette (a design plugin and feature, one model and one runtime plugin and
feature) plus the resource's own design/model/runtime projects and
features, and the button handler listed as hand-written - it is yours,
not generated at build time.

## Step 3 - Generate

```bash
python bin/palettekit generate -d examples/ui-showcase/palette.yaml -o build/ui-showcase
```

Real output, trimmed:

```text
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.uishowcase.palette.uishowcase.help
[palettekit] projects rendered at <workdir>/build/ui-showcase/workspace
```

No `created ...` lines appear because every file under `logic/` already
exists in this example. (If you delete one, the next `generate` recreates
it as a stub and prints `[palettekit] created <path> - this file is
yours; it is never overwritten`.) Generation writes `build/ui-showcase/workspace/`:
for the activity, `.design`, `.model`, `.runtime` plugins and their
features; for the resource, `showcaseclient.design/model/runtime` plus
features; and a `.help` bundle. Worth opening:

- `.../showcaseclient.design/.../sections/ShowcaseClientConnectionSection.java`
  (and `...TLSSection`, `...AdvancedSection`, `...TagsSection`) - the
  generated resource editor sections. `ShowcaseClientTagsSection` is the
  generated table section for the `tags` array.
- `.../uishowcase.design/schema/RunShowcaseSchema.xsd` - `RunShowcaseInput`
  and `RunShowcaseOutput`, generated from the `input`/`output` lists.
- The generated `.ecore` model still contains `legacyHost` and the two
  Diagnostics fields, even though one is hidden and the other two have no
  generated control.

Your files are `palette.yaml`, `logic/RunShowcaseSynchronousActivity.java`
and the two files under `logic/design/`. Everything under `build/` is
output you can delete.

## Step 4 - Write the activity logic

There are three hand-written Java files. All three are complete in this
example; this step explains what each line that matters does, so you can
change them with confidence.

### Runtime logic: `logic/RunShowcaseSynchronousActivity.java`

[`RunShowcaseSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/RunShowcaseSynchronousActivity.java)
extends the generated `RunShowcaseActivityBase`. You implement one method,
`execute(input)`, and return a typed `RunShowcaseOutput`. You never touch
XML - the base class decodes the process input and encodes your output.

- `@Property public RunShowcase activityConfig;` is injected by BW and is
  how you read the General-tab properties:
  `activityConfig.getConfigFile()`, `getWorkDir()`, `getRunAt()`,
  `getTargetActivity()`, and the table rows (next point). Keep this field
  exactly as it is.
- `@Property(name = "ShowcaseClient") public ShowcaseClientResource showcaseClient;`
  is the shared-resource instance picked in the **Showcase Client**
  property. BW injects it at run time; while a process is being edited it
  may be unbound, so the code reads it null-safely (`<not bound>`). Each
  resource field has a getter (`getEndpoint()`, `getPort()`,
  `getScheme()`, `getMode()`, `getDebugLevel()` - the last one is a
  Diagnostics custom-section field, which proves the model-only field
  reached runtime). The password-type `getToken()` returns the decrypted
  token; the demo prints only whether one is set, never the value. Do the
  same in real code: use secrets, do not log them.
- The table property is typed. `activityConfig.getHeaders()` returns one
  `RunShowcaseHeadersEntry` per row, and each row exposes
  `getName()`, `getValue()`, `getRetries()` (an `int`) and `isEnabled()`
  (a `boolean`). The demo walks the rows and counts the enabled ones -
  there is no string to parse and no JSON to decode.
- `input.getRequest()` reads the mapped process input; `output.setResponse(...)`
  fills the required output field. A required field you leave unset faults
  at run time; any exception you throw becomes an activity fault carrying
  its message (this activity declares no fault schema).

### Design-time button: `logic/design/RunShowcaseTestConnectionButtonHandler.java`

[`RunShowcaseTestConnectionButtonHandler.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/design/RunShowcaseTestConnectionButtonHandler.java)
is called when **Test Connection** is clicked in Studio. It is not part
of the runtime: it runs in the Studio UI thread, during design time, when
no process is running.

The contract is one method:

```java
public void onClick(org.eclipse.swt.widgets.Shell shell, RunShowcase model) {
    MessageDialog.openInformation(shell, "Button clicked",
            "The Test Connection button was clicked.");
}
```

`shell` is the clicked button's shell (the parent for dialogs such as
`MessageDialog`), and `model` is the activity's EMF model object, so the
handler can read or modify the activity's other properties. A new handler
instance is created per click. The generated section calls `onClick`
inside a recording command on its transactional editing domain, so plain
model setters here are recorded as one undoable command and mark the
process dirty - do not open a second transaction, do not touch the model
from a background thread, and do not retain `shell` or `model` after the
call returns.

### Hand-written section: `logic/design/ShowcaseClientDiagnosticsSection.java`

[`ShowcaseClientDiagnosticsSection.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/design/ShowcaseClientDiagnosticsSection.java)
is the **Diagnostics** section declared under `customSections`. It exists
because the two Diagnostics fields are model-only: PaletteKit generated
their attributes, defaults and runtime getters, but no controls.

- It extends BW's `AbstractBWSharedResourceSection` and sits in the same
  package as the generated sections, so `build` compiles it into the
  design bundle. `getSectionHeaderLabel()` returns `"Diagnostics"` - the
  `label` from `customSections`.
- `createChildControl(...)` builds the two rows with BW's field factory
  (`createAttributeBindingText`) and keeps the fields in `debugLevelBindingField`
  / `traceFileBindingField`.
- `initBindings()` binds each control to its model attribute through
  `getBindingManager().bind(field, getInput(), ShowcaseclientPackage.eINSTANCE.getShowcaseClient_DebugLevel())`
  (and `..._TraceFile()`). That binding is what saves edits back into the
  resource instance.

If you add a field with `section: Diagnostics` to `palette.yaml`, you must
add its control and binding here yourself - nothing generates it.

### Design-time connection check: `logic/design/ShowcaseClientConnectionTester.java`

[`ShowcaseClientConnectionTester.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/ui-showcase/logic/design/ShowcaseClientConnectionTester.java)
backs the **Test Connection** button that `testConnection: true` adds to the
resource editor. PaletteKit creates the file once and never overwrites it.

- Its one method, `TestResult test(ShowcaseClient config)`, receives the
  typed resource model with the values currently in the editor and returns
  `new TestResult(ok, message)`. The generated button runs it on a
  background thread, so a slow network call never freezes Studio, and shows
  the message next to the button. Any exception you throw is caught and
  shown as a failure.
- This example only checks the configuration: the endpoint must be a valid
  URI with a host and the port must be 1-65535. It deliberately makes no
  network call, so you can try it anywhere. In a real connector you would
  open a connection here and report what happened.
- It lives in the **design** bundle only (it runs inside Studio, not in the
  engine), so it must not depend on your runtime classes. Put shared logic
  in a small helper that both sides can use, or duplicate the check.
- Use it in Studio: open the resource, clear the Endpoint and click the
  button to see the failure message, then enter a valid endpoint and click
  again. The button's rendering has not yet been checked in a running
  Studio.

## Step 5 - Build

```bash
python bin/palettekit build -d examples/ui-showcase/palette.yaml -o build/ui-showcase --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar lines and the EMF cache hashes vary per build):

```text
[palettekit] rendering UI Showcase 1.0.0
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.uishowcase.palette.uishowcase.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.uishowcase.palette.uishowcase.model (cached ...)
[palettekit] EMF codegen com.acme.bw.uishowcase.sharedresource.showcaseclient.model (cached ...)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.model (12 files)
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.model (13 files)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.design (8 files)
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.design (6 files)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime (3 files)
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.runtime (13 files)
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.design.feature
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.model.feature
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.runtime.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.design.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.model.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime.feature
[palettekit] publishing p2 repository
  Generation completed with success [2 seconds].
[palettekit] wrote 9 documentation file(s) to build/ui-showcase/dist/palette/1.0.0/doc
[palettekit] demo archive build/ui-showcase/dist/UIShowcase-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at build/ui-showcase/dist/palette/1.0.0
```

What the build checks, in order: the generated workspace verifies
(`workspace verification passed`); EMF codegen turns each `.ecore` model
into Java (cached when the model is unchanged); `javac` compiles every
bundle against the JDK shipped with BW, including *your* three logic
files copied into the design and runtime bundles; jars and feature
projects are assembled; Eclipse's p2 publisher writes the repository
Studio installs from; the HTML user guide is written into the palette;
and the assembled palette is verified (`palette verification passed`).
`--no-install` stops here - nothing is copied into your BW installation.
Output lands in `build/ui-showcase/workspace/` (projects) and
`build/ui-showcase/dist/` (palette at `dist/palette/1.0.0/`, plus
`UIShowcase-1.0.0.zip`). Any `javac` `Note:` lines are compiler advisories
about generated code, not errors.

## Step 6 - Install

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. The commands in this step and Step 7 are
documented in the CLI reference and the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/).

1. **Close BusinessWorks Studio first.** Installing design bundles into a
   running Studio can leave it working with half-installed plugins.
2. Run:

   ```bash
   python bin/palettekit install -d examples/ui-showcase/palette.yaml -o build/ui-showcase --bw-home "$BW_HOME"
   ```

3. Install copies the palette to `$BW_HOME/bw/palettes/uishowcase/1.0.0`,
   writes the `.link` file BW reads at startup, p2-installs the design
   bundles into Studio and refreshes the launch configuration. If you
   previously installed with `--no-studio`, the drawer will not appear -
   plain `install` (without `--no-studio`) is what puts the design
   bundles into Studio.
4. **Restart Studio.** Palette link files are read at startup, so the
   palette appears only after a restart.
5. Verify: expand the **UI Showcase** drawer in the palette view -
   `RunShowcase` is listed with its custom icon instead of the generated
   placeholder initials. `palettekit doctor --bw-home "$BW_HOME"` checks
   the palette link, the palette directory and `lib/bwextension.ini`.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

The file/directory/datetime/table/activityReference and button widgets are
compile-verified; their Studio rendering has not been exercised.

1. Create (or open) a BW application in Studio.
2. Create the shared resource: *Shared Resources -> New*, pick
   **UI Showcase Client**, and fill in the form. Work through the
   sections as a checklist:
   - **Connection:** change **Scheme** between `HTTP` and `HTTPS` and watch
     **Port** follow (8080 / 443, the `valueMap`). Type an endpoint that does
     not start with `http` and read the validation tooltip. Try to set
     **Port** outside 1-65535. Notice **Region** cannot be edited,
     **Tenant** has no module-property marker, and there is no **Legacy
     Host** field.
   - Set **Mode** to `TOKEN`: **Token** appears with a ` *`, **Manual Hint**
     appears, and **Notes** becomes editable. Set it back to `NONE` and
     watch all three change again. Open **Default Headers** and add a
     name/value pair; open **Certificate File** and use **Browse...**.
   - **TLS:** untick **Use TLS** and watch the **SSL Client** picker
     disappear; tick it again. The **Identity Provider** picker uses the
     identity viewer - both pickers list existing resources of their type
     in your project (create an SSL Client resource first if the list is
     empty).
   - **Diagnostics:** the hand-written section shows **Debug Level**
     (default `INFO`) and **Trace File** - controls no generated section
     produced.
   - **Advanced:** expand **Audit Trail** (it starts collapsed), and add a
     row to **Tags** - the second column is a checkbox.
3. Open a process, expand the **UI Showcase** drawer, and drag
   **RunShowcase** into the process.
4. In the activity's General tab, set **Showcase Client** to the resource
   you just created. Set **Config File** with the file picker (only
   `*.json` / `*.xml` are offered), **Working Directory** with the
   directory picker, **Run At** with the calendar/time picker, and
   **Target Activity** with the activity picker (only Timer and Invoke
   activities are offered, because of `activityFilter`). Add two rows to
   the **Headers** table, one enabled and one disabled. Click
   **Test Connection** - the dialog from your button handler appears.
5. On the Input tab, map a string such as `"ping"` to the **request**
   input.
6. Run it: right-click the `.application` project and choose **Run As >
   BW Application** (or **Debug As**). The `response` output should read,
   with one enabled header row and the default resource values:

   ```text
   RunShowcase got 'ping' (configFile=<your path>, workDir=<your path>, runAt=2026-01-01T09:00:00, targetActivity=<name>, enabledHeaders=1, endpoint=https://api.example.com:443 (scheme=HTTPS, mode=NONE, token=not set, debugLevel=INFO))
   ```

   Change **Mode** to `TOKEN`, set a token, re-run: `token=set` changes,
   but the token value itself never appears in the output. Toggle a
   header row off and re-run: `enabledHeaders` drops.

Known gotcha: after installing a new palette, delete the old
BWApplication run configuration (**Run > Run Configurations**) if a run
reports a missing bundle (`Missing Constraint: Require-Capability
com.tibco.bw.palette`). The old launch configuration points at the
previous bundle set; deleting it forces Studio to create a fresh one on
the next run.

## Step 8 - Generate and run a demo application (optional)

This step needs the palette already installed (Step 6), because it drives
BW's headless designer; it has not yet been checked against a running
BusinessWorks installation.

This palette has no bundled demo application (`demo.appDir` is not set),
so let PaletteKit create one:

```bash
python bin/palettekit test -d examples/ui-showcase/palette.yaml -o build/ui-showcase --bw-home "$BW_HOME" --generate-demo
```

`--generate-demo` uses BW's headless designer (`bwdesign`) to create a
module, a `.application` project and a main process under
`build/ui-showcase/demo-bwapp/`: a Timer starter feeding `RunShowcase`,
with sample property values and a simple input mapping written into the
generated process (the headless console has no activity-configuration
commands). Sample values come from the descriptor: the first enum value
for combos, a plausible path for file/directory pickers, an ISO-8601
value for `datetime`, and the Timer activity name for
`activityReference`. The **Headers** table and the **Test Connection**
button are skipped - a table holds typed rows, not a scalar sample
value, and a button has no value to configure. No `.bwt` test is created.
Generation is refused over an existing non-empty target unless you pass
`--force`, and the descriptor's own folders are never overwritten unless
you pass `--demo-dir` explicitly. Import the two generated projects into
Studio and run the `.application` as in Step 7. See
[Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

## Try it yourself

1. **Add a combo option.** Add `WSS` to the `scheme` enum and a `0` entry
   for it in the `valueMap`. Re-run `validate` (passes), `generate`, and
   `build --no-install`; in Studio, `WSS` is offered and choosing it sets
   the port to 0 - then notice the port spinner's minimum of 1 fights the
   mapped value, and fix the range.
2. **Add a table column.** Add an `urgent` boolean column
   (`editor: checkbox`) to the Headers table in `palette.yaml`. After
   `generate`, the generated `RunShowcaseHeadersEntry` has `isUrgent()`;
   logic that does not use it still compiles, and the new column appears
   in Studio with empty rows.
3. **Change the button.** Edit the dialog text in
   `logic/design/RunShowcaseTestConnectionButtonHandler.java`, rebuild
   with `build --no-install`, reinstall, restart Studio: the new text
   shows. Editing the file under `build/` instead would be lost on the
   next build - `logic/design/` is the copy that compiles.
4. **Bind a custom-section field in logic.** `traceFile` (Diagnostics)
   already has a runtime getter. Print `showcaseClient.getTraceFile()`
   in the response next to `debugLevel`, rebuild, and see the value you
   typed into the hand-written section at run time.
5. **Show a field only for one mode.** Give `notes` a
   `visibleWhen: { field: mode, equals: TOKEN }` in addition to its
   `enabledWhen`, rebuild and reinstall: in `NONE` mode the field
   disappears entirely instead of merely being disabled.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Load fails: a rule on `debugLevel`/`traceFile` is rejected | custom-section fields are model-only; there is no generated section to implement `visibleWhen`/`enabledWhen`/`requiredWhen` | remove the rule and implement the behaviour in `ShowcaseClientDiagnosticsSection.java` |
| Load fails: `moduleProperty: true` on `runAt`, `headers` or `targetActivity` | `datetime`, `table` and `activityReference` cannot be module properties (the calendar field has no databinding value property; the others are bound manually) | remove the key - these controls default to `moduleProperty: false` |
| Load fails: `default`, `enum` or `type` on the `table`/`button` property | a table holds typed rows (no scalar default, rows start empty) and a button holds no value at all | declare only `columns` for the table, and only `name`/`label`/`tooltip`/`tab`/`visibleWhen`/`enabledWhen` for the button |
| Load fails: `fileExtensions` on the directory property | dialog filters apply to the file picker only | move `fileExtensions` to a `control: file` property; `fileDialogTitle` is allowed on both pickers |
| Load fails: icon is rejected | the file must be a non-empty PNG of at most 1 MiB; an SVG is rejected | supply a PNG (32x32 transparent is recommended) |
| **Token** / **Manual Hint** not visible in the editor | `visibleWhen` on `mode`: with the default `NONE`, Token is hidden and Manual Hint shows only when mode is not `NONE` | set **Mode** to `TOKEN` |
| **Port** changes by itself | `valueMap` from `scheme`: HTTP maps to 8080, HTTPS to 443 | expected behaviour; edit the port after choosing the scheme if you need a non-default port |
| **Legacy Host** is nowhere in the editor | `hidden: true` - the attribute exists and is saved, it is just not rendered | remove `hidden` if you want the control back |
| SSL Client / Identity Provider pickers are empty | the pickers list existing BW resources of that type in the project | create an SSL Client (or Identity Provider) shared resource in the same project first |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | stale launch configuration from before this palette was installed | delete the old BWApplication run configuration (**Run > Run Configurations**) and run again |
| Drawer does not appear after install | Studio reads palette links at startup, or the install stopped before the Studio p2 step (`--no-studio`) | restart Studio; re-run plain `install`; check with `palettekit doctor --bw-home "$BW_HOME"` |
| Response says `endpoint=<not bound>` | no **UI Showcase Client** instance is bound in the Showcase Client property | create the resource (Step 7, step 2) and select it on the activity |

## Next steps

- [SDK Palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sdk-palette/) -
  how a palette holding several activity shapes (starter, sync, async,
  dynamic schema) differs from this single-activity catalogue.
- [GraphQL Connector](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/graphql-connector/) -
  the same vocabulary used by a realistic connector, with a shared
  resource bound to four activities and real logic.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/) -
  every key, including the ones this example does not use (custom tabs,
  `valuesFrom`, groups on activity properties).
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/) -
  the `logic/` boundary, faults with data, and `processContext()`.
- [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/) and
  [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/) -
  palette/activity/shared-resource vocabulary and the
  validate-to-install pipeline in full.
