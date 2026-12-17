# Dynamic Schema

You will build a small palette with one activity, `RouteMessage`, whose
input and output shape is **not fixed when you write the palette**. The
designer who uses the activity picks the shape in BusinessWorks Studio, in
the Input and Output Editor tabs. By the end you will know what "dynamic"
means, what PaletteKit generates for it, and the one thing your runtime
code must do itself: read the picked element and branch on it.

## Use case

An integration team routes the same message to several downstream systems.
Each downstream system expects a different XML element, and the routing
process is written by project developers who should not have to rebuild
the palette every time a new element appears. `RouteMessage` sits in the
process, receives one message, and passes it on under the routing key you
configured. Because the activity is dynamic, each developer picks that
instance's input and output element in Studio instead of asking the palette
team for a new activity type.

## What you will learn

- `schema: dynamic` and when to use it instead of `schema: inline`:
  [Schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode)
- The Input/Output Editor classes, schema tree and creation strategy that a
  dynamic activity generates:
  [Schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode)
- The QName model features that store the designer's pick, and how to read
  them in logic with `activityConfig.getInputElementQName()`:
  [Dynamic schema activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#dynamic-schema-activities)
- Throwing a typed fault with data (`RouteMessageFaultException`):
  [Faults with data](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#faults-with-data)
- The difference between `generate`, `build --no-install` and `install`:
  [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/#build-vs-install)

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
dynamic-schema/
  palette.yaml                                        the descriptor - you edit this
  README.md                                           this guide
  logic/
    RouteMessageSynchronousActivity.java              your runtime logic - you edit this
```

Everything else (`build/workspace/`, `build/dist/`) is generated and safe
to delete.

## Step 1 - Understand the descriptor

Terms used below: a **palette** is the installable plugin you see as a
drawer in Studio; an **activity** is one step you drag into a process; a
**process** is the flow you draw in Studio; an **application** is the BW
project bundle you run. The full descriptor is
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/dynamic-schema/palette.yaml).
Read it in chunks.

Palette identity:

```yaml
palette:
  name: DynamicTools
  displayName: Dynamic Tools
  package: com.acme.bw.dynamictools
  namespace: http://ns.acme.com/bw/palette/dynamictools
  version: 1.0.0
  provider: ACME Corp
```

- `name` becomes the activity type prefix (`bw.dynamictools.routemessage`)
  and bundle names.
- `displayName` is the drawer label in Studio: **Dynamic Tools**.
- `package` becomes the Java and Eclipse bundle package.
- `namespace` is the base of the generated schema namespace.
- `version` and `provider` are shown in Studio and p2 metadata.

The activity:

```yaml
activities:
  - name: RouteMessage
    kind: sync
    schema: dynamic
    description: Routes a message using a schema chosen in the Input/Output Editor.
```

- `name: RouteMessage` is the activity type. Its generated elements are
  `RouteMessageInput`, `RouteMessageOutput` and `RouteMessageFault`.
- `kind: sync` means the activity runs inside the process flow and returns
  a value, as opposed to a **starter**, which starts a process.
- `schema: dynamic` is the lesson of this example. With `schema: inline`
  the `input`/`output` lists below *are* the schema and there are no
  editor tabs. With `dynamic`, Studio gets Input and Output Editor tabs
  and the designer picks a root element **per activity instance** (per
  placed copy in a process). Your descriptor lists a *default* shape for
  the instance where nothing is picked.

Properties (shown in the activity's property tabs in Studio):

```yaml
    properties:
      - { name: routingKey, label: Routing Key, default: "default" }
      - { name: failOnUnknown, label: Fail On Unknown, type: boolean, default: "false", tab: advanced }
```

- `routingKey` appears in the General tab. The logic prefixes the message
  with it (`default:hello`).
- `failOnUnknown` appears in the Advanced tab (`tab: advanced`). When it
  is checked, the logic faults instead of continuing if the designer
  picked an element this code does not know.
- `default: "false"` is quoted because YAML would otherwise read it as a
  boolean.

Default input, output and fault shapes:

```yaml
    input:
      - { name: message, type: string }
    output:
      - { name: routedMessage, type: string }
      - { name: routeName, type: string, optional: true }
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: errorMessage, type: string, optional: true }
```

These lists generate the default XSD elements and the typed Java beans
(`RouteMessageInput`, `RouteMessageOutput`) your logic uses. `optional:
true` means the element may be missing (`minOccurs="0"`). The fault fields
become data you attach to a thrown fault (Step 4). Remember: for a dynamic
activity these are only the *default* shape — the editors can point an
instance at another element.

## Step 2 - Validate and plan

```bash
palettekit validate -d examples/dynamic-schema/palette.yaml
palettekit plan -d examples/dynamic-schema/palette.yaml
```

Real output, trimmed paths only:

```console
$ palettekit validate -d examples/dynamic-schema/palette.yaml
[palettekit] VALID: DynamicTools 1.0.0 (1 activities, 0 shared resources)
$ palettekit plan -d examples/dynamic-schema/palette.yaml
Dynamic Tools 1.0.0
  package   com.acme.bw.dynamictools
  namespace http://ns.acme.com/bw/palette/dynamictools
  provider  ACME Corp

Activities (1):
  RouteMessage       sync     schema=dynamic  in=1  out=2  fault=2 advanced=1

Shared resources (0):
  -

Generated bundles:
  one design, one model and one runtime plugin, plus one design and one model feature (5 Eclipse projects)

Per activity:
  RouteMessage: signature, palette entry, SCR component, SyncActivity, input editor, output editor, QName model features
```

Read the last line slowly: `input editor, output editor, QName model
features` only appear because `schema: dynamic`. `plan` writes nothing; it
is the fastest check after every descriptor edit.

## Step 3 - Generate

```bash
palettekit generate -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build
```

Real output (`<workdir>` stands for your example folder):

```console
$ palettekit generate -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build
[palettekit] generated Studio help bundle com.acme.bw.dynamictools.palette.dynamictools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

`generate` renders five Eclipse projects under `build/workspace/` (design,
model and runtime bundles plus a design and a model feature). The files that matter here:

- `...design/.../routemessage/RouteMessageInputEditorSection.java` and
  `RouteMessageOutputEditorSection.java` — the two editor tabs.
- `...design/.../routemessage/RouteMessageSchemaEditorTree.java` and
  `RouteMessageSchemaCreationStrategy.java` — how the picked element tree
  is shown and created.
- `...design/schema/RouteMessageSchema.xsd` — the default
  `RouteMessageInput`/`Output`/`Fault` elements from Step 1.
- QName features in the model (`...model/.../RouteMessage.java`):
  `getInputElementQName()` and `getOutputElementQName()`.

Generated files are rewritten on every generate/build. The only files that
are yours are `palette.yaml` and `logic/RouteMessageSynchronousActivity.java`;
`generate` copies your logic into the workspace once and never overwrites
the original under `logic/`.

## Step 4 - Write the activity logic

Open
[`logic/RouteMessageSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/dynamic-schema/logic/RouteMessageSynchronousActivity.java).
This example ships a real implementation, not a stub. Walk through it:

```java
import javax.xml.namespace.QName;
```

`QName` is the type of the editor selection: a namespace plus a local
name, such as `{http://example.com/orders}OrderInput`. `null` means the
designer picked nothing.

```java
    @Property
    public RouteMessage activityConfig;
```

BW injects the activity's property values into this field. Keep it: your
logic reads General/Advanced properties and the editor selection through
it. Note that its getters return the configured **text**:
`getFailOnUnknown()` returns the string `"true"`, not a boolean, so the
code compares with `"true".equals(...)`.

```java
        final QName inputElement = activityConfig.getInputElementQName();
        final QName outputElement = activityConfig.getOutputElementQName();
```

This is the runtime half of "dynamic", and the most important lines in the
example:

> The Input/Output Editor selection is **design-time only**. BW stores the
> picked element in the activity model, but nothing in the generated
> runtime reads it for you, and the generated base class does not reshape
> the output element either (it still writes the default
> `RouteMessageOutput`). Your `execute` must read the QNames itself and
> branch: route these fields, log that element name, or fault — whatever
> the picked shape requires. If you never call these getters, picking a
> different element in Studio changes nothing at run time.

The rest of `execute` does three things:

1. It logs the job id and both QNames at debug level, so a run shows which
   element each instance picked (`processContext()` returns the current
   job, or `null` outside an engine execution).
2. It faults with `errorCode=EMPTY_MESSAGE` when `message` is empty. The
   helper at the bottom builds a `RouteMessageFault` bean and wraps it in
   `RouteMessageFaultException(code, message, data)`; the process error
   branch can then read `errorCode`/`errorMessage`.
3. When **Fail On Unknown** is checked, it faults with
   `errorCode=UNKNOWN_ELEMENT` if either picked element is not the default
   pair. A real connector lists every element it supports here and writes
   that element's fields; this teaching example only knows the default
   pair, on purpose.

Finally it sets the output: `routedMessage` is `"<routingKey>:<message>"`
and `routeName` echoes the Routing Key property. Required output fields
must be set, or the activity faults.

## Step 5 - Build

```bash
palettekit build -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar qualifier timestamps and doc counts vary):

```console
$ palettekit build -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build --bw-home "$BW_HOME" --no-install
[palettekit] rendering Dynamic Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.dynamictools.palette.dynamictools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.dynamictools.palette.dynamictools.model (cached ...)
[palettekit] javac com.acme.bw.dynamictools.palette.dynamictools.model (11 files)
[palettekit] javac com.acme.bw.dynamictools.palette.dynamictools.design (10 files)
[palettekit] javac com.acme.bw.dynamictools.palette.dynamictools.runtime (15 files)
[palettekit] jar com.acme.bw.dynamictools.palette.dynamictools.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.dynamictools.palette.dynamictools.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.dynamictools.palette.dynamictools.design.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] demo archive <workdir>/build/dist/DynamicTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`build` re-renders, runs EMF code generation for the model, compiles all
bundles with the JDK and p2 tooling from your BW installation, and
assembles the installable palette under `build/dist/`. `--no-install`
stops there: nothing in `$BW_HOME` or Studio changed. Compile errors in
your `logic/` file fail here, with the Java file and line named.

## Step 6 - Install

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. Installing while Studio is open can leave it
holding the old bundles. The steps below are documented in the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio);
run them only when you are ready to change your BW installation. Then:

```bash
palettekit install -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build --bw-home "$BW_HOME"
```

This copies the palette into `$BW_HOME` (`bw/palettes/dynamictools/…`),
writes the `.link` file BW reads at startup, p2-installs the design
bundles into Studio and refreshes the launch configuration. A successful
install prints, among its lines, the link file it wrote
(`[palettekit] link file …`). Restart Studio afterwards, then verify:
open a process and expand the **Dynamic Tools** drawer in the palette
view — `RouteMessage` should be listed.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio after install.
2. Create (or open) a BW module and `.application` project, and open a
   process in the module.
3. In the palette view, expand the **Dynamic Tools** drawer and drag
   **RouteMessage** into the process.
4. Double-click the activity. In the **General** tab, leave **Routing Key**
   at `default`. Open the **Advanced** tab and confirm **Fail On Unknown**
   is unchecked.
5. Open the **Input Editor** tab. This tab only exists because
   `schema: dynamic`. Note what is picked: with no pick, the instance uses
   the default `RouteMessageInput` with the `message` field. Pick or
   define a different root element and save the process.
6. Open the **Output Editor** tab and make the same observation for
   `RouteMessageOutput`.
7. Map a string such as `"hello"` to the `message` input (Input tab or a
   mapping from the previous activity), then run: right-click the
   `.application` project and choose **Run As > BW Application** (or
   **Debug As**).
8. With the default elements, read the activity output in the run result:
   `routedMessage` should be `default:hello` and `routeName` should be
   `default`.
9. Now repeat with **Fail On Unknown** checked and a non-default element
   picked in either editor. The activity should fault with
   `errorCode=UNKNOWN_ELEMENT` — that fault is the proof that your logic,
   not BW, consumed the editor selection. Uncheck the box and run again:
   the same process now runs with the default typed shape.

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
palettekit test -d examples/dynamic-schema/palette.yaml -o examples/dynamic-schema/build --bw-home "$BW_HOME" --generate-demo
```

It creates `<out>/demo-bwapp/` with a module, an `.application` project and
a main process (a Timer starter feeding `RouteMessage`), writes sample
property values and a simple `message` mapping into the process, then
validates the application. No `.bwt` test is created. Import the generated
projects into Studio and run the `.application` as in Step 7; the expected
default-element result is `routedMessage=default:<sample message>`. The
generated demo does not exercise a picked editor element — do that check
by hand as in Step 7.

## Try it yourself

1. **Make the default shape required everywhere.** Set `default: "false"`
   to `default: "true"` for `failOnUnknown`, then validate, build and
   reinstall. Expect: plan still passes; a default-element run still
   works, but any picked non-default element now faults with
   `UNKNOWN_ELEMENT`.
2. **Shrink the default output.** Remove `routeName` from `output:`, keep
   the logic line `output.setRouteName(routeName);`, and rebuild. Expect:
   `validate` still passes, but `build` fails at `javac` naming that line —
   the typed beans follow the descriptor, and the compiler tells you
   exactly what to fix.
3. **Add a third known element.** In the logic, treat one specific local
   part (for example `PriorityInput`) as known next to `RouteMessageInput`,
   rebuild, and run with that element picked and **Fail On Unknown**
   checked. Expect: no `UNKNOWN_ELEMENT` fault for that pick.
4. **Log the pick.** Change the debug line to also print
   `inputElement.getNamespaceURI()`. Expect: the engine log shows the full
   `{namespace}local` QName you picked in the editor, or `null` when you
   pick nothing.

After exercises 1, 3 and 4, re-run `validate`, then `build --no-install`,
and reinstall before judging Studio behaviour.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ValueError: activity RouteMessage: schema must be one of ['dynamic', 'inline']` | Typo such as `schema: dynamik` | Use exactly `schema: dynamic` or `schema: inline` |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` | `build`/`install` ran without a BW home | Set `BW_HOME` (Step "Before you start") or pass `--bw-home "$BW_HOME"` |
| No Input/Output Editor tabs in Studio | The installed palette was built from a descriptor with `schema: inline`, or Studio still has the old version | Check `schema: dynamic`, rebuild, reinstall, restart Studio |
| Picking a different element changes nothing at run time | Expected if your logic never reads the QNames — the selection is design-time only | Read `getInputElementQName()`/`getOutputElementQName()` in `execute` and branch (Step 4) |
| Fault `UNKNOWN_ELEMENT` | **Fail On Unknown** is checked and a picked element is not `RouteMessageInput`/`RouteMessageOutput` | Uncheck it, pick the default element, or teach the logic that element (Try it yourself 3) |
| Fault `EMPTY_MESSAGE` | The `message` input was left unmapped or mapped to an empty string | Map a non-empty string to `message` |
| Palette drawer missing after install | Studio was open during install, or only `--no-studio` ran | Close Studio, run plain `palettekit install`, restart Studio (see [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install)) |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration from an older palette version | Delete it under **Run > Run Configurations** and run again |

## Next steps

- [Async Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/async-activity/):
  the same palette shape, but the activity completes through BW's async
  callback instead of returning directly.
- [SDK Palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sdk-palette/):
  inline and dynamic schemas side by side in one palette.
- [Descriptor reference — Schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode)
  and [Writing activity logic — Dynamic schema activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#dynamic-schema-activities)
  for the full rules.
