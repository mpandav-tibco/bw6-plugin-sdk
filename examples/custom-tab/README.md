# Custom Tab

You will build a palette with one activity, `FetchReport`, that has the
usual generated property tabs **plus one tab you write yourself**:
**Diagnostics**. By the end you will know why a hand-written tab exists,
how PaletteKit reserves model-only properties for it, how to implement its
section class under `logic/design/`, and how values typed into your tab
reach the runtime logic exactly like values from generated tabs.

## Use case

A reporting activity has two everyday settings — an endpoint and a timeout
— that every developer touches. It also has troubleshooting settings — a
debug level and a trace file — that only support engineers open, usually
while a call is already failing. Mixing both kinds into the General tab
clutters the form everyone sees. So the palette author declares a separate
**Diagnostics** tab and hand-writes its controls: a debug-level choice and
a trace-file field tailored to the support workflow. The process flow is
unchanged; only the activity's property dialog gains a tab that the
generated form could not express.

## What you will learn

- `customTabs` and why a hand-written tab exists:
  [Custom tabs](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#custom-tabs)
- Model-only properties: `tab: <custom tab>` creates the model attribute
  and runtime getter, but no generated control:
  [Custom tabs](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#custom-tabs)
- Implementing a section class (`AbstractBWTransactionalSection`):
  `getModelClass()`, `initBindings()` and `doCreateControl()`:
  [Custom sections](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#custom-sections)
  (the shared-resource analogue of the same mechanism)
- Binding a control to a model attribute with generated EMF accessors
  (`TabToolsPackage.eINSTANCE.getFetchReport_DebugLevel()`):
  [Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- How hand-written files under `logic/design/` are compiled into the
  design bundle:
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#the-boundary)

## Before you start

You need:

- TIBCO BusinessWorks 6.12 or 6.13 with Business Studio (the commands in
  this guide were run with 6.13). `validate`, `plan` and `generate` work
  without BW; `build`, `install` and Studio steps need it.
- Python 3.10 or newer, and the `palettekit` command. From a checkout you
  can run `./bin/palettekit` (Windows: `python bin\palettekit`) instead.
- About 35–45 minutes, including Studio steps. The commands themselves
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
custom-tab/
  palette.yaml                                        the descriptor - you edit this
  README.md                                           this guide
  logic/
    FetchReportSynchronousActivity.java               your runtime logic - you edit this
    design/
      FetchReportDiagnosticsSection.java              your hand-written Diagnostics tab - you edit this
```

Everything else (`build/workspace/`, `build/dist/`) is generated and safe
to delete. Note the extra folder: `logic/design/` holds design-time code
(the tab UI) that PaletteKit copies into the design bundle, just as
`logic/` holds runtime code.

## Step 1 - Understand the descriptor

Terms used below: a **palette** is the installable plugin you see as a
drawer in Studio; an **activity** is one step you drag into a process; a
**process** is the flow you draw in Studio; an **application** is the BW
project bundle you run; a **module property** is a value stored in the BW
module and referenced from many activities. The full descriptor is
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/custom-tab/palette.yaml).
Read it in chunks.

Palette identity:

```yaml
palette:
  name: TabTools
  displayName: Tab Tools
  package: com.acme.bw.tabtools
  namespace: http://ns.acme.com/bw/palette/tabtools
  version: 1.0.0
  provider: ACME Corp
```

- `name` becomes the activity type prefix (`bw.tabtools.fetchreport`)
  and bundle names.
- `displayName` is the drawer label in Studio: **Tab Tools**.
- `package` becomes the Java and Eclipse bundle package.
- `namespace` is the base of the generated schema namespace.

The activity declares its hand-written tab first:

```yaml
activities:
  - name: FetchReport
    description: Fetches a report with an optional hand-written Diagnostics tab.
    kind: sync
    customTabs:
      - { name: Diagnostics, label: Diagnostics }
```

`customTabs` is a list of `{name, label}`. `name` is a Java identifier
(unique per activity); `label` is the tab caption in Studio and defaults
to `name`. Four names are reserved and rejected — `General`, `Advanced`,
`Input`, `Output` — because those tabs are generated. Declaring a custom
tab does two things: PaletteKit registers a real Studio property tab
(`bw.tabtools.fetchreport.diagnostics` in the generated `plugin.xml`),
and it creates the hand-written section skeleton for you under
`logic/design/` (Step 3). It generates **no controls** for the tab.

Properties: generated tabs first, then the model-only pair:

```yaml
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com/reports" }
      - { name: timeout, label: Timeout (seconds), type: int, default: "30", tab: advanced }
      - { name: debugLevel, label: Debug Level, default: INFO, tab: Diagnostics }
      - { name: traceFile, label: Trace File, tab: Diagnostics }
```

- `endpoint` has no `tab`, so it lands in the generated **General** tab.
- `timeout` has `tab: advanced`, so it lands in the generated **Advanced**
  tab.
- `debugLevel` and `traceFile` have `tab: Diagnostics`. This is the
  second half of the mechanism: such a property becomes a **model
  attribute only**. PaletteKit generates its EMF attribute (with the
  `INFO` default), its runtime getter `activityConfig.getDebugLevel()`,
  and *no control anywhere*. If nobody binds it, the value can never be
  edited in Studio — which is exactly why the section in Step 4 exists.
- Conditional rules (`visibleWhen`/`enabledWhen`/`requiredWhen`) are
  rejected on custom-tab properties at load time, because there is no
  generated section to implement them. If your tab needs conditional
  behaviour, code it in your section class.

Input and output:

```yaml
    input:
      - { name: reportId, type: string }
    output:
      - { name: reportText, type: string }
      - { name: debugLevel, type: string, optional: true }
```

`schema` is absent, so it defaults to `inline`: fixed schema, no
Input/Output Editor tabs. Note the deliberate echo: the **output** field
`debugLevel` reports back the value the designer typed into the
Diagnostics tab, so a run proves the binding worked (Step 7).

## Step 2 - Validate and plan

```bash
palettekit validate -d examples/custom-tab/palette.yaml
palettekit plan -d examples/custom-tab/palette.yaml
```

Real output:

```console
$ palettekit validate -d examples/custom-tab/palette.yaml
[palettekit] VALID: TabTools 1.0.0 (1 activities, 0 shared resources)
$ palettekit plan -d examples/custom-tab/palette.yaml
Tab Tools 1.0.0
  package   com.acme.bw.tabtools
  namespace http://ns.acme.com/bw/palette/tabtools
  provider  ACME Corp

Activities (1):
  FetchReport        sync     schema=inline   in=1  out=2  fault=0 advanced=1 customTabs=Diagnostics

Shared resources (0):
  -

Generated bundles:
  one design, one model and one runtime plugin, plus one design and one model feature (5 Eclipse projects)

Per activity:
  FetchReport: signature, palette entry, SCR component, SyncActivity, custom tab "Diagnostics" section (hand-written)
```

Read the last line: `custom tab "Diagnostics" section (hand-written)` is
PaletteKit telling you this tab's UI is your responsibility.
`customTabs=Diagnostics` in the activity summary echoes the declaration.
`plan` writes nothing; run it after every descriptor edit.

## Step 3 - Generate

```bash
palettekit generate -d examples/custom-tab/palette.yaml -o examples/custom-tab/build
```

Real output (`<workdir>` stands for your example folder):

```console
$ palettekit generate -d examples/custom-tab/palette.yaml -o examples/custom-tab/build
[palettekit] generated Studio help bundle com.acme.bw.tabtools.palette.tabtools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

`generate` renders the Eclipse projects under `build/workspace/`. For
this example, check three things:

- `logic/design/FetchReportDiagnosticsSection.java` already exists in
  this example (PaletteKit created it once, when the example was first
  generated, and never overwrites it). If you delete it, the next
  `generate`/`build` recreates a fresh skeleton — your edits would be
  lost, so delete it only to start over.
- The generated design `plugin.xml` registers three sections for
  `FetchReport` — `FetchReportGeneralSection`
  (`bw.tabtools.fetchreport.general`), `FetchReportAdvancedSection`
  (`bw.tabtools.fetchreport.advanced`) and your
  `FetchReportDiagnosticsSection` (`bw.tabtools.fetchreport.diagnostics`) —
  plus a `propertyTab` entry carrying the **Diagnostics** label. That
  registration is what makes Studio show the tab; your class only
  supplies its contents.
- A copy of your section (package line kept in sync) lands in the design
  bundle's `src/` next to the generated sections, so `build` compiles it
  like any other design code.

Your files are `palette.yaml`, `logic/FetchReportSynchronousActivity.java`
and `logic/design/FetchReportDiagnosticsSection.java`. Everything under
`build/` is generated.

## Step 4 - Write the activity logic

There are two hand-written files. Runtime first, then the tab itself.

### Runtime: model-only properties arrive through the same getters

Open
[`logic/FetchReportSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/custom-tab/logic/FetchReportSynchronousActivity.java).
It ships a real implementation:

```java
    @Property
    public FetchReport activityConfig;
```

BW injects the activity configuration here. All four properties are read
the same way — `getEndpoint()` (General), `getTimeout()` (Advanced,
arriving as the string `"30"`), `getDebugLevel()` and `getTraceFile()`
(Diagnostics). The runtime cannot tell, and does not care, which tab a
value came from: a model-only property is a normal model attribute.

`execute` builds `reportText` from the endpoint and timeout, appends
`trace to <file>` when a trace file is set, logs the job id
(`processContext()`, `null` outside an engine execution) with the
Diagnostics values at debug level, and echoes the debug level into the
optional output field `debugLevel`. That echo is your end-to-end proof in
Step 7: change the tab value, run, and see it come back.

### Design time: why a hand-written tab exists, and how to implement it

Generated sections cover the standard controls (text, combo, checkbox,
spinner, file pickers…). A hand-written tab exists for everything the
generator does not produce: a composite widget, a picker with custom
dialog logic, several controls kept in sync by hand, or — as here — a
separate troubleshooting page whose contents should not be generated into
the everyday forms. The price is explicit: PaletteKit creates the model
attributes and registers the tab, and **you** create the controls and
bindings.

Open
[`logic/design/FetchReportDiagnosticsSection.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/custom-tab/logic/FetchReportDiagnosticsSection.java).
It ships complete, not as a TODO. The three methods that matter:

```java
public class FetchReportDiagnosticsSection extends AbstractBWTransactionalSection {

    private Text debugLevel;
    private AttributeBindingField debugLevelField;
    private Text traceFile;
    private AttributeBindingField traceFileField;
```

Extend BW's `AbstractBWTransactionalSection`, and keep one widget plus one
binding field per property. The field pair is what lets BW's binding
manager (and its module-property support) treat your hand-written control
like a generated one.

```java
    @Override
    protected Class<?> getModelClass() {
        return FetchReport.class;
    }
```

`getModelClass()` names the EMF activity class this tab edits. Studio
passes it an instance of that class as the section input.

```java
    @Override
    protected Composite doCreateControl(final Composite root) {
        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);

        BWFieldFactory.getInstance().createLabel(parent, "Debug Level", true);
        debugLevel = BWFieldFactory.getInstance().createTextBox(parent);
        debugLevelField = BWFieldFactory.getInstance().createAttributeBindingField(
                parent, AttributeBindingField.getAllModes(), debugLevel,
                PropertyTypeQnameConstants.STRING_PRIMITIVE, false);
        debugLevelField.setDefaultPropertyPrefix("DebugLevel");
        // ... same shape again for Trace File ...
        return parent;
    }
```

`doCreateControl` builds the widgets: a two-column composite, a label, a
text box from `BWFieldFactory`, and an `AttributeBindingField` wrapping
it. `getAllModes()` offers the same editing modes as generated fields
(including the module-property chooser), `STRING_PRIMITIVE` declares the
value type, and `false` marks it as not required. `setDefaultPropertyPrefix`
names the module property this control binds to by default. This is the
only place widgets are created — implement a section by adding controls
here, in label/control pairs.

```java
    @Override
    protected void initBindings() {
        getBindingManager().bind(debugLevelField, getInput(),
                TabToolsPackage.eINSTANCE.getFetchReport_DebugLevel());
        getBindingManager().bind(traceFileField, getInput(),
                TabToolsPackage.eINSTANCE.getFetchReport_TraceFile());
    }
```

`initBindings()` is how model-only properties bind — the heart of the
mechanism. `getBindingManager().bind(field, getInput(), feature)` connects
your control to the EMF feature `getFetchReport_DebugLevel()` /
`getFetchReport_TraceFile()` on the activity instance Studio handed you.
From then on BW keeps widget and model in sync both ways, marks the
process dirty on edits inside its transaction, and persists the value
with the process. Your runtime getter `activityConfig.getDebugLevel()`
reads exactly this feature. To add a property to the tab: declare it in
`palette.yaml` with `tab: Diagnostics`, add a widget pair in
`doCreateControl`, and add one `bind(...)` line here.

## Step 5 - Build

```bash
palettekit build -d examples/custom-tab/palette.yaml -o examples/custom-tab/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar qualifier timestamps vary):

```console
$ palettekit build -d examples/custom-tab/palette.yaml -o examples/custom-tab/build --bw-home "$BW_HOME" --no-install
[palettekit] rendering Tab Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.tabtools.palette.tabtools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.tabtools.palette.tabtools.model (cached ...)
[palettekit] javac com.acme.bw.tabtools.palette.tabtools.model (11 files)
[palettekit] javac com.acme.bw.tabtools.palette.tabtools.design (7 files)
[palettekit] javac com.acme.bw.tabtools.palette.tabtools.runtime (13 files)
[palettekit] jar com.acme.bw.tabtools.palette.tabtools.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.tabtools.palette.tabtools.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.tabtools.palette.tabtools.design.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] demo archive <workdir>/build/dist/TabTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`build` re-renders, runs EMF code generation (which creates the
`getFetchReport_DebugLevel()` feature your section binds), compiles the
design bundle — including your `logic/design/` section, 7 design files
here — and assembles the palette under `build/dist/`. `--no-install`
stops there: `$BW_HOME` and Studio are untouched. A typo in your section
class fails here at `javac` for the design bundle, with the file named.

## Step 6 - Install

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. Installing while Studio is open can leave it
holding the old bundles. The steps below are documented in the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio);
run them only when you are ready to change your BW installation. Then:

```bash
palettekit install -d examples/custom-tab/palette.yaml -o examples/custom-tab/build --bw-home "$BW_HOME"
```

This copies the palette into `$BW_HOME` (`bw/palettes/tabtools/…`), writes
the `.link` file BW reads at startup, p2-installs the design bundles into
Studio and refreshes the launch configuration. A successful install
prints, among its lines, the link file it wrote
(`[palettekit] link file …`). Restart Studio afterwards, then verify:
open a process and expand the **Tab Tools** drawer in the palette view —
`FetchReport` should be listed.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio after install.
2. Create (or open) a BW module and `.application` project, and open a
   process in the module.
3. In the palette view, expand the **Tab Tools** drawer and drag
   **FetchReport** into the process.
4. Double-click the activity. The **General** tab shows **Endpoint**; the
   **Advanced** tab shows **Timeout (seconds)**. Neither shows the
   Diagnostics properties — they are model-only.
5. Open the **Diagnostics** tab — the tab your section class provides.
   You should see a **Debug Level** text box (preset to `INFO` from the
   descriptor default) and an empty **Trace File** text box. Type `DEBUG`
   in **Debug Level** and a path such as `C:\temp\fetch-report.log` in
   **Trace File**, then close and reopen the activity dialog: both values
   should still be there, because `initBindings()` bound them to the
   model.
6. Map a string such as `"R-42"` to the `reportId` input, then run:
   right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**).
7. Read the activity output. Expected:
   `reportText` = `Report R-42 from https://example.com/reports (timeout 30s) trace to C:\temp\fetch-report.log`
   and `debugLevel` = `DEBUG` — the hand-written tab's value, echoed by
   the runtime logic. Change **Debug Level** to `TRACE`, save, run again,
   and the output follows.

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
palettekit test -d examples/custom-tab/palette.yaml -o examples/custom-tab/build --bw-home "$BW_HOME" --generate-demo
```

It creates `<out>/demo-bwapp/` with a module, an `.application` project and
a main process (a Timer starter feeding `FetchReport`), writes the
generated properties' sample values (the endpoint default, timeout `30`)
and a simple `reportId` mapping into the process, then validates the
application. No `.bwt` test is created; hand-written-tab properties have
no generated control to sample, so they keep their descriptor defaults
(`debugLevel=INFO`). Import the generated projects into Studio and run the
`.application` as in Step 7 — expected output:
`reportText=Report <sample id> from https://example.com/reports (timeout 30s)`,
`debugLevel=INFO`. To exercise the Diagnostics tab itself, edit the
activity in Studio as in Step 7.

## Try it yourself

1. **Add a third model-only property.** Declare
   `- { name: auditNote, label: Audit Note, tab: Diagnostics }`, add its
   widget pair in `doCreateControl` and one `bind(...)` line in
   `initBindings()` using the generated `getFetchReport_AuditNote()`
   feature, then validate and rebuild. Expect: `plan` still passes;
   `validate` fails first if you forget the property name in the tab
   (`tab 'Diagnostic'` error in Troubleshooting) — until all three places
   agree, the build tells you which one is missing.
2. **Change the label only.** Rename the `Diagnostics` tab label in
   `customTabs:` to `Support`. Rebuild and reinstall. Expect: the Studio
   tab caption changes; property names, bindings and runtime values do
   not.
3. **Make the section prove itself.** In `doCreateControl`, preset the
   trace-file text box before binding (create it with initial text
   `C:\temp\default.log`). Rebuild, reinstall, and open a fresh
   `FetchReport`. Expect: the field shows your preset; save and run —
   `reportText` ends with `trace to C:\temp\default.log`.
4. **Try a rule on the custom tab — and watch it refuse.** Add
   `visibleWhen: { field: debugLevel, equals: DEBUG }` to `traceFile` and
   run `validate` only. Expect the `INVALID` error from Troubleshooting.
   Undo it, and implement the same show/hide behaviour yourself in
   `initBindings()` listeners if you really need it.

After exercises 1–3, re-run `validate`, then `build --no-install`, and
reinstall before judging Studio behaviour.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ValueError: property debugLevel: tab 'Diagnostic' must be one of [advanced, general] or a declared custom tab (Diagnostics)` | The `tab:` value does not match any declared `customTabs` name | Spell it exactly as declared (here: `Diagnostics`) |
| `[palettekit] INVALID: ValueError: activity FetchReport: property 'traceFile' visibleWhen is on custom tab 'Diagnostics'; conditional rules are not generated for custom tabs (implement them in your hand-written section class)` | A conditional rule was put on a model-only property | Remove the rule and implement the behaviour in your section class |
| No **Diagnostics** tab in Studio | The section class is missing or does not compile into the design bundle, or the palette was not reinstalled after a descriptor change | Check `logic/design/FetchReportDiagnosticsSection.java` exists, rebuild (Step 5 must compile the design bundle), reinstall, restart Studio |
| Tab shows, but values do not save | `initBindings()` never binds the field, or binds the wrong EMF feature | Add/fix the `bind(...)` line with `TabToolsPackage.eINSTANCE.getFetchReport_<Property>()` (Step 4) |
| `javac` fails naming `FetchReportDiagnosticsSection.java` after a descriptor edit | You renamed the tab or a property, but the hand-written class still references the old generated names | Update the class to the new `getFetchReport_<Property>()` feature, or revert the descriptor |
| My edits to the Diagnostics section vanished | The file under `logic/design/` was deleted and `generate` recreated the fresh skeleton | Keep the file (it is created once and never overwritten while it exists); restore your version from version control |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` | `build`/`install` ran without a BW home | Set `BW_HOME` (see "Before you start") or pass `--bw-home "$BW_HOME"` |
| Palette drawer missing after install | Studio was open during install, or only `--no-studio` ran | Close Studio, run plain `palettekit install`, restart Studio (see [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install)) |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration from an older palette version | Delete it under **Run > Run Configurations** and run again |

## Next steps

- [Property Rules](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/property-rules/):
  conditional behaviour on generated tabs — the generated counterpart of
  hand-writing it yourself.
- [UI Showcase](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/):
  `customSections` on shared resources work like custom tabs here, for
  resource editors instead of activity tabs.
- [Descriptor reference — Custom tabs](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#custom-tabs)
  for the naming rules and registration details.
