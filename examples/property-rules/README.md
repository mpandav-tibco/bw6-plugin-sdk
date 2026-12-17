# Property Rules

You will build a palette with one activity, `FetchData`, whose property
form **reacts to what the designer types**: choosing an authentication type
shows or hides the credential fields and marks them required, checking a
box enables the proxy host, and an Advanced-tab switch controls the
tracing fields. By the end you will know the three conditional rules —
`visibleWhen`, `enabledWhen`, `requiredWhen` — what each one does to the
Studio form, and why your runtime code must still check the same
conditions itself.

## Use case

A data-fetch activity can run anonymously, or with basic credentials, and
optionally through a proxy. Project developers configure dozens of
instances of this activity. If the form always shows username, password
and proxy host, developers fill in fields that will never be used, and
empty required-looking fields cause confusion. With rules, the form shows
only what the chosen options need: credentials appear (starred as
required) only for basic auth, the proxy host wakes up only when a proxy
is used, and tracing fields stay out of the way until tracing is switched
on. The process that runs the activity looks the same either way; only the
configuration form changes.

## What you will learn

- `visibleWhen`, `enabledWhen` and `requiredWhen` on activity properties,
  and the difference between hiding, disabling and star-marking a field:
  [Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- The same three rules on shared-resource fields, and the aliases
  (`notEquals`, `in`, `showWhen`):
  [Conditional rules](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#conditional-rules)
- Why a rule may only reference a property **in the same tab**, and which
  property types may control a rule:
  [Conditional rules](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#conditional-rules)
- Reading boolean properties in logic (they arrive as the string `"true"`):
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#a-sync-activity)
- The `validate` → `plan` → `generate` → `build` loop:
  [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#pipeline-stages)

## Before you start

You need:

- TIBCO BusinessWorks 6.12 or 6.13 with Business Studio (the commands in
  this guide were run with 6.13). `validate`, `plan` and `generate` work
  without BW; `build`, `install` and Studio steps need it.
- Python 3.10 or newer, and the `palettekit` command. From a checkout you
  can run `./bin/palettekit` (Windows: `python bin\palettekit`) instead.
- About 30–40 minutes, including Studio steps. The commands themselves
  take a few minutes after the first build.

Set `BW_HOME` to the folder that contains `bw/<version>` and `studio/`:

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.13"
    ```

=== "Windows (Git Bash)"

    ```bash
    export BW_HOME="C:/tibco/bw6/6.13"
    ```

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.13
    ```

Run the commands below from the repository root. In PowerShell, pass
`--bw-home "$env:BW_HOME"` where the commands say `--bw-home "$BW_HOME"`.

## The files in this example

```text
property-rules/
  palette.yaml                              the descriptor - you edit this
  README.md                                 this guide
  logic/
    FetchDataSynchronousActivity.java       your runtime logic - you edit this
```

Everything else (`build/workspace/`, `build/dist/`) is generated and safe
to delete.

## Step 1 - Understand the descriptor

Terms used below: a **palette** is the installable plugin you see as a
drawer in Studio; an **activity** is one step you drag into a process; a
**process** is the flow you draw in Studio; an **application** is the BW
project bundle you run. The full descriptor is
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/property-rules/palette.yaml).
Read it in chunks.

Palette identity:

```yaml
palette:
  name: PropertyRules
  displayName: Property Rules
  package: com.acme.bw.propertyrules
  namespace: http://ns.acme.com/bw/palette/propertyrules
  version: 1.0.0
  provider: ACME Corp
```

- `name` becomes the activity type prefix (`bw.propertyrules.fetchdata`)
  and bundle names.
- `displayName` is the drawer label in Studio: **Property Rules**.
- `package` becomes the Java and Eclipse bundle package.
- `namespace` is the base of the generated schema namespace.

The activity and its General-tab rules:

```yaml
activities:
  - name: FetchData
    description: Fetches data using the configured authentication.
    kind: sync
    schema: inline
    properties:
      - { name: authType, label: Auth Type, enum: [NONE, BASIC], default: "NONE" }
      - name: username
        label: Username
        visibleWhen: { field: authType, equals: BASIC }
        requiredWhen: { field: authType, equals: BASIC }
      - name: password
        label: Password
        type: password
        visibleWhen: { field: authType, equals: BASIC }
        requiredWhen: { field: authType, equals: BASIC }
      - { name: useProxy, label: Use Proxy, type: boolean, default: "false" }
      - name: proxyHost
        label: Proxy Host
        enabledWhen: { field: useProxy, equals: true }
```

Meet the three rules, one at a time:

- **`visibleWhen` hides the whole row.** `username` and `password` have
  `visibleWhen: { field: authType, equals: BASIC }`. *Before:* with
  **Auth Type** = `NONE` (the default), the General tab shows only
  **Auth Type**, **Use Proxy** and **Proxy Host** — two rows are simply
  absent and excluded from the layout. *After:* the moment the designer
  picks `BASIC` in the **Auth Type** combo, **Username** and **Password**
  appear. The user never sees credentials for an anonymous fetch.
- **`requiredWhen` star-marks the label — it does not validate.** Both
  credential fields also carry `requiredWhen` on the same condition.
  *Before* (`NONE`): no labels to mark. *After* picking `BASIC`, the
  labels read `Username *` and `Password *`. That `*` is the whole
  effect: Studio does not save-block an empty starred field, and the
  engine does not check it either (see Step 4 — your logic re-checks).
- **`enabledWhen` keeps the row visible but disables it.** `proxyHost`
  has `enabledWhen: { field: useProxy, equals: true }`. *Before:*
  **Use Proxy** is unchecked, so **Proxy Host** is shown greyed out and
  cannot be edited. *After:* checking **Use Proxy** enables the text
  field (and its controls) recursively. The designer sees that a proxy
  host exists, but only in the mode where it matters.

Rule anatomy: `{ field: <controlling property>, equals: <value> }`. The
controlling property must be in the **same tab** — General-tab rules
cannot read Advanced-tab properties or vice versa. Here `authType` (a
combo from `enum`) and `useProxy` (a checkbox from `type: boolean`) are
legal controllers; password, spinner, file and several other controls
cannot drive a rule.

The Advanced tab repeats the pattern with its own controller:

```yaml
      - { name: traceEnabled, label: Trace Enabled, type: boolean, default: "false", tab: advanced }
      - name: tracePath
        label: Trace Path
        tab: advanced
        enabledWhen: { field: traceEnabled, equals: true }
      - name: diagnosticNote
        label: Diagnostic Note
        tab: advanced
        visibleWhen: { field: traceEnabled, equals: true }
```

`tab: advanced` puts a property in the Advanced tab (the tab is generated
only because at least one property asks for it). Here checking **Trace
Enabled** both *enables* **Trace Path** (greyed out before) and *shows*
**Diagnostic Note** (absent before) — both rule kinds on one switch, in
their own tab.

Input and output:

```yaml
    input:
      - { name: requestId, type: string }
    output:
      - { name: status, type: string }
```

`schema: inline` means these lists are the fixed schema: the activity
receives `requestId` and returns `status`. There is no fault schema, so
any exception from the logic becomes a plain activity fault carrying its
message.

## Step 2 - Validate and plan

```bash
palettekit validate -d examples/property-rules/palette.yaml
palettekit plan -d examples/property-rules/palette.yaml
```

Real output:

```console
$ palettekit validate -d examples/property-rules/palette.yaml
[palettekit] VALID: PropertyRules 1.0.0 (1 activities, 0 shared resources)
$ palettekit plan -d examples/property-rules/palette.yaml
Property Rules 1.0.0
  package   com.acme.bw.propertyrules
  namespace http://ns.acme.com/bw/palette/propertyrules
  provider  ACME Corp

Activities (1):
  FetchData          sync     schema=inline   in=1  out=1  fault=0 advanced=3

Shared resources (0):
  -

Generated bundles:
  one design, one model and one runtime plugin, plus one design and one model feature (5 Eclipse projects)

Per activity:
  FetchData: signature, palette entry, SCR component, SyncActivity
```

Notice `advanced=3`: three properties declare `tab: advanced`, so an
Advanced tab will be generated. `plan` writes nothing; run it after every
descriptor edit, especially after adding a rule.

## Step 3 - Generate

```bash
palettekit generate -d examples/property-rules/palette.yaml -o examples/property-rules/build
```

Real output (`<workdir>` stands for your example folder):

```console
$ palettekit generate -d examples/property-rules/palette.yaml -o examples/property-rules/build
[palettekit] generated Studio help bundle com.acme.bw.propertyrules.palette.propertyrules.help
[palettekit] projects rendered at <workdir>/build/workspace
```

`generate` renders the Eclipse projects under `build/workspace/`. For
this example, open the two generated section classes:

- `...design/.../fetchdata/FetchDataGeneralSection.java` — one row per
  General property. It holds an `updateVisibility()` method that reads
  the **Auth Type** combo text and the **Use Proxy** checkbox: credential
  rows are set visible and excluded from the layout, their labels gain or
  lose the trailing ` *`, and the proxy row is enabled recursively.
  `initBindings()` calls `updateVisibility()` at the end, and listeners on
  the controlling controls call it again on every change — that is why
  the form reacts while you type.
- `...design/.../fetchdata/FetchDataAdvancedSection.java` — the same
  shape for the Advanced tab, ruled by **Trace Enabled**.

You never edit these generated sections; the rules in `palette.yaml` are
your input. Your files are `palette.yaml` and
[`logic/FetchDataSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/property-rules/logic/FetchDataSynchronousActivity.java),
which `generate` copies into the workspace and never overwrites.

## Step 4 - Write the activity logic

This example ships a real implementation, not a stub. The important
lesson: **rules shape the form only**. A process saved with `BASIC` auth
and empty credentials still runs, so the logic re-checks the rule
conditions at run time.

```java
    @Property
    public FetchData activityConfig;
```

BW injects the configured property values here. Two details matter:

- Getters return the configured **text**. A boolean property such as
  **Use Proxy** arrives as the string `"true"`, so the code writes
  `"true".equals(activityConfig.getUseProxy())` — never compare it to a
  Java `boolean`.
- `processContext()` (from the generated base class) returns the current
  job inside `execute`, or `null` outside an engine execution. The code
  logs its job id at debug level.

The run-time re-check mirrors `requiredWhen`:

```java
        if ("BASIC".equals(authType)
                && (isEmpty(activityConfig.getUsername()) || isEmpty(activityConfig.getPassword()))) {
            throw new IllegalArgumentException(
                    "username and password are required when Auth Type is BASIC");
        }
```

Any exception thrown from `execute` becomes an activity fault carrying
that message, so a misconfigured saved process fails loudly instead of
fetching with missing credentials. The rest of the method builds the
`status` output from the same properties the rules govern:
`FETCH <requestId> auth=<type>`, plus `user=…` for basic auth, `proxy=…`
when a proxy host is set, and `trace=…` when tracing is on. Required
output fields must be set or the activity faults.

## Step 5 - Build

```bash
palettekit build -d examples/property-rules/palette.yaml -o examples/property-rules/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar qualifier timestamps vary):

```console
$ palettekit build -d examples/property-rules/palette.yaml -o examples/property-rules/build --bw-home "$BW_HOME" --no-install
[palettekit] rendering Property Rules 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.propertyrules.palette.propertyrules.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.propertyrules.palette.propertyrules.model (cached ...)
[palettekit] javac com.acme.bw.propertyrules.palette.propertyrules.model (11 files)
[palettekit] javac com.acme.bw.propertyrules.palette.propertyrules.design (6 files)
[palettekit] javac com.acme.bw.propertyrules.palette.propertyrules.runtime (13 files)
[palettekit] jar com.acme.bw.propertyrules.palette.propertyrules.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.propertyrules.palette.propertyrules.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.propertyrules.palette.propertyrules.design.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] demo archive <workdir>/build/dist/PropertyRules-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`build` re-renders, runs EMF code generation, compiles every bundle with
the JDK and p2 tooling from your BW installation, and assembles the
palette under `build/dist/`. `--no-install` stops there: `$BW_HOME` and
Studio are untouched. A rule mistake (cross-tab reference, illegal
controller) is usually caught earlier, by `validate` — see
Troubleshooting.

## Step 6 - Install

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. Installing while Studio is open can leave it
holding the old bundles. The steps below are documented in the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio);
run them only when you are ready to change your BW installation. Then:

```bash
palettekit install -d examples/property-rules/palette.yaml -o examples/property-rules/build --bw-home "$BW_HOME"
```

This copies the palette into `$BW_HOME` (`bw/palettes/propertyrules/…`),
writes the `.link` file BW reads at startup, p2-installs the design
bundles into Studio and refreshes the launch configuration. A successful
install prints, among its lines, the link file it wrote
(`[palettekit] link file …`). Restart Studio afterwards, then verify:
open a process and expand the **Property Rules** drawer in the palette
view — `FetchData` should be listed.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio after install.
2. Create (or open) a BW module and `.application` project, and open a
   process in the module.
3. In the palette view, expand the **Property Rules** drawer and drag
   **FetchData** into the process.
4. Double-click the activity and open the **General** tab. With every
   default untouched you should see exactly three rows: **Auth Type**
   (`NONE`), **Use Proxy** (unchecked) and greyed-out **Proxy Host**. No
   **Username**, no **Password**.
5. Pick `BASIC` in **Auth Type**. **Username** and **Password** appear,
   labelled `Username *` and `Password *`. Type a username and password.
   Pick `NONE` again: both rows disappear.
6. Pick `BASIC` once more, then check **Use Proxy**. **Proxy Host** becomes
   editable; uncheck it and it greys out again (its text stays saved).
7. Open the **Advanced** tab. **Trace Enabled** is unchecked, **Trace
   Path** is greyed out, and **Diagnostic Note** is absent. Check
   **Trace Enabled**: **Trace Path** becomes editable and
   **Diagnostic Note** appears.
8. Map a string such as `"req-1"` to the `requestId` input, set
   **Auth Type** to `BASIC` with credentials filled in, then run:
   right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Read the activity
   output: `status` should be `FETCH req-1 auth=BASIC user=<your username>`.
9. Clear the password (leave **Auth Type** at `BASIC`) and run again. The
   activity faults with
   `username and password are required when Auth Type is BASIC` — the
   `*` in Studio did not stop you, the runtime check did.

Gotcha after installing a *new* palette version: if a run reports a
missing bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`),
delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again — Studio rebuilds it from the installed
palette.

## Step 8 - Generate and run a demo application (optional)

This palette has no `demo.appDir`, so there is no bundled sample
application. Once the palette is installed in Studio, you can ask
PaletteKit to create one with BW's headless designer (`bwdesign`) — this step
has not yet been checked against a running BusinessWorks installation; see
[Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign):

```bash
palettekit test -d examples/property-rules/palette.yaml -o examples/property-rules/build --bw-home "$BW_HOME" --generate-demo
```

It creates `<out>/demo-bwapp/` with a module, an `.application` project and
a main process (a Timer starter feeding `FetchData`), writes the sample
property values (`Auth Type` = first enum value, `NONE`) and a simple
`requestId` mapping into the process, then validates the application. No
`.bwt` test is created. Import the generated projects into Studio and run
the `.application` as in Step 7; with the sample values the expected
output is `status=FETCH <sample requestId> auth=NONE`.

## Try it yourself

1. **Add a rule with `in`.** Give **Proxy Host** a second condition, for
   example `enabledWhen: { field: authType, in: [BASIC] }` is not allowed
   twice on one property — instead add a new property `proxyPort` with
   `enabledWhen: { field: useProxy, equals: true }`. Re-run `validate`,
   `build --no-install`, reinstall, and check the General tab: the new
   row greys and wakes with **Use Proxy**.
2. **Break the same-tab rule on purpose.** Change `tracePath`'s rule to
   `enabledWhen: { field: authType, equals: BASIC }` and run `validate`
   only. Expect the `INVALID` error in Troubleshooting — then undo it.
   This is the fastest way to feel why rules cannot cross tabs.
3. **Hide instead of disable.** Change `proxyHost` from `enabledWhen` to
   `visibleWhen` on `useProxy`. Rebuild and reinstall. Expect: unchecked
   **Use Proxy** now removes the **Proxy Host** row entirely instead of
   greying it out.
4. **Make the star mean more.** In the logic, also fault when
   **Use Proxy** is checked but **Proxy Host** is empty. Rebuild, then run
   a process with the proxy checked and no host. Expect a fault whose
   message names the proxy host — your new runtime check, not a form rule.

After exercises 1, 3 and 4, re-run `validate`, then `build --no-install`,
and reinstall before judging Studio behaviour.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ValueError: activity FetchData: property 'tracePath' enabledWhen references property 'authType' in tab 'general', but 'tracePath' is in tab 'advanced'; conditional rules can only reference a property in the same tab` | The rule points at a property in another tab | Reference a property declared in the same tab (`general` vs `advanced`) |
| `validate` passes but the ruled field never appears | The `equals` value does not match any real value (for example `equals: BASICX` instead of `BASIC`) — validation checks shape, not your data | Compare spelling and case with the controller's `enum` values or its `true`/`false` |
| Username/Password visible but the activity faults about credentials | The process was saved (or edited) with `BASIC` and empty fields; `requiredWhen` only adds ` *` | Fill both fields, or fix the saved values; the runtime check in Step 4 is doing its job |
| **Proxy Host** editable while **Use Proxy** is unchecked in an old process | The process was saved against an older palette version | Reinstall the current palette, restart Studio, and re-check the activity |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` | `build`/`install` ran without a BW home | Set `BW_HOME` (see "Before you start") or pass `--bw-home "$BW_HOME"` |
| Palette drawer missing after install | Studio was open during install, or only `--no-studio` ran | Close Studio, run plain `palettekit install`, restart Studio (see [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install)) |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration from an older palette version | Delete it under **Run > Run Configurations** and run again |

## Next steps

- [UI Showcase](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/):
  the same three rules on shared-resource fields, alongside every other
  field key.
- [Descriptor reference — Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
  for which controls may drive a rule and which may only be targets.
- [Custom Tab](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/custom-tab/):
  when generated sections are not enough and you hand-write a tab.
