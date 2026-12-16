# Signal-In Activity

You will build a palette with one **Signal-In** activity, `SignalReceived`.
A Signal-In looks like a starter — it is an event source with no input —
but it does the opposite job: it does **not** start a process. A process
that is already running reaches the Signal-In, pauses, and waits there
until a matching signal arrives; then that same process instance continues
with the signal's data. By the end you will know how that waiting is
matched to the right process instance (**correlation**), why the demo
application needs Single AppNode activation, and how the generated demo
wires all of it up for you.

## Use case

An order process starts when an order arrives. It checks the order, then
it must wait for the payment system to confirm the money arrived before it
ships anything. That wait happens *inside* the running process: the
process already exists, holding the order data, and it cannot continue
until the "payment received" signal shows up.

That is a Signal-In. The process reaches `SignalReceived`, parks, and BW
delivers the next matching signal to exactly that process instance. A
starter cannot do this job — a starter creates a *new* instance per event
and knows nothing about the order the process is already holding. And a
plain in-process activity cannot do it either: it would have to block a
thread polling for the signal. The Signal-In parks the instance and lets
BW wake it when the signal — matched by a shared **correlation key**,
think of it as a ticket number printed on both the order and the payment
notice — arrives:

```text
starter (kind: starter)     EVENT -> activity -> NEW process instance
Signal-In (kind: signalin)  running process -> activity ... signal ... -> SAME instance resumes
```

## What you will learn

- `kind: signalin` and how it differs from `starter` at design time:
  [Descriptor reference — Kinds](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#kinds)
- The `palette:` block (name, package, displayName, namespace):
  [Descriptor reference — palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- An activity with **no** Advanced tab (no `tab: advanced` property):
  [Descriptor reference — Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- Output-only schema for an event source:
  [Descriptor reference — Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- The event-source lifecycle (`onStart`, `emit(...)`, `isStarted()`) —
  the same runtime shape as a starter:
  [Writing activity logic — A starter activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#a-starter-activity-event-source)
- Why the generated demo needs a Timer starter, Single AppNode activation
  and Conversation correlation — and the fault you get without the
  correlation set:
  [Running and testing — Generate the demo application](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign)
- What `validate`, `plan`, `generate` and `build --no-install` do:
  [CLI reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/CLI/)

## Before you start

You need:

- **TIBCO BusinessWorks 6 and Business Studio.** This example was verified
  with BW 6.13; BW 6.12 works the same way for these steps.
- **Python 3.10 or newer**, used by the `palettekit` command-line tool.
- About **40 minutes** the first time you follow this page. It helps to
  have done the
  [Starter Only example](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/starter-only/)
  first, because the runtime code here is the same shape — only the
  design-time registration and the waiting behaviour differ.

`palettekit` needs to know where BW is installed. That folder is called
`BW_HOME`. Set it once per terminal:

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.13"    # your BW installation folder
    ```

=== "Windows (Git Bash)"

    ```bash
    export BW_HOME="C:/tibco/bw6/6.13"    # your BW installation folder
    ```

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.13   # your BW installation folder
    ```

All commands in this guide run from the root of the PaletteKit repository
checkout and use `./bin/palettekit`. On Windows in PowerShell use
`.\bin\palettekit.cmd` in place of `./bin/palettekit`. The Windows launcher
runs the `python` found on your `PATH`; if that is not Python 3.10+, set
`PALETTEKIT_PYTHON` to your Python executable first.

## The files in this example

```text
examples/signalin-activity/
  palette.yaml                            the descriptor — you edit this
  README.md                               this guide
  logic/
    SignalReceivedEventSource.java        your Java logic — you edit this
  build/                                  generated output — safe to delete,
                                          created by generate/build below
```

Only `palette.yaml` and `logic/` are yours. PaletteKit creates the file in
`logic/` once and never overwrites it. Everything under `build/` is
regenerated from those two places on every run.

## Step 1 - Understand the descriptor

Terms used below, in plain words:

- **Palette** — the installable plugin. It is the drawer of activities you
  see in Studio's palette view.
- **Activity** — one reusable step you drag into a process.
- **Process instance** — one run of a process.
- **Signal** — an event that wakes a *waiting* process instance. A signal
  does not create an instance; it is delivered to one that already exists.
- **Correlation** — the matching rule between a waiting instance and a
  signal. Both sides carry a key (for example an order number). BW
  delivers the signal only to the instance whose key matches. Without a
  match, the instance keeps waiting.
- **Single AppNode** — an application activation mode where the whole
  application runs on one engine node (`scalable="false"` in the process).
  A waiting Signal-In must be woken on the node where its instance lives,
  so the demo process uses this mode.

This is the whole descriptor, `palette.yaml`:

```yaml
palette:
  name: SignalTools
  displayName: Signal Tools
  package: com.acme.bw.signaltools
  namespace: http://ns.acme.com/bw/palette/signaltools
  version: 1.0.0
  provider: ACME Corp

activities:
  - name: SignalReceived
    kind: signalin
    schema: inline
    description: Waits inside a running process for a signal and continues with the signal data.
    properties:
      - { name: signalName, label: Signal Name, default: "order-received" }
    output:
      - { name: signalId, type: string }
      - { name: payload, type: string }
```

Chunk by chunk:

- `palette.name: SignalTools` — the palette's machine name. It becomes part
  of the activity ID (`bw.signaltools.signalreceived`) and of class names.
  `displayName: Signal Tools` is the human label on the Studio drawer.
  `package` becomes the Java package and the Eclipse bundle names.
  `namespace` is the XML namespace of the generated schemas. `version` and
  `provider` end up in the bundle metadata Studio shows.
- `activities[].name: SignalReceived` — the activity type name. It prefixes
  everything generated: the `SignalReceivedOutput` schema element, the
  `SignalReceivedEventSource` Java class, the icons.
- `kind: signalin` — the key line (aliases `signal-in` and `signal_in` are
  accepted and normalised to `signalin`). The runtime is the same typed
  event source as a starter — `SignalReceivedEventSource` extends a
  generated `SignalReceivedActivityBase extends EventSource`, with
  `emit(...)` delivering `SignalReceivedOutput`. What differs is the
  design-time registration produced in Step 3: `type="Signalin"` *without*
  the starter-only `isEventSource`/`canCreateInstance` attributes, ecore
  activitytype `Signal-In` instead of `Process Starter`. That difference
  is why Studio will not let you drop it as the first activity: a
  Signal-In can only be reached by a process that is already running.
- `schema: inline` — input/output/fault fields are fixed in this file.
- `description` — the tooltip text for the activity in the palette drawer.
- `properties:` — one field, `signalName`, on the **General** tab with
  default `order-received`. There is no `tab: advanced` property, so **no
  Advanced tab is generated** for this activity (an empty Advanced tab
  would otherwise appear in Studio). In your Java code the property is
  read through `activityConfig.getSignalName()`.
- `output:` — the signal payload: `signalId` and `payload`, both required.
  There is **no `input:` list**: nothing feeds a Signal-In from the
  process; the data flows the other way — when the signal arrives, the
  output becomes available to the next activity in the waiting instance.
- No `fault:` list. An event source has no fault channel back to a caller.

No `sharedResources:` and no `demo:` block — one activity, one property,
two output fields. The demo application in Step 8 is generated, not
shipped.

## Step 2 - Validate and plan

`validate` parses the descriptor and checks it. `plan` prints what would be
generated, without writing anything. Neither needs BW installed:

```bash
./bin/palettekit validate -d examples/signalin-activity/palette.yaml
./bin/palettekit plan -d examples/signalin-activity/palette.yaml
```

Real output (captured from this example):

```console
[palettekit] VALID: SignalTools 1.0.0 (1 activities, 0 shared resources)
Signal Tools 1.0.0
  package   com.acme.bw.signaltools
  namespace http://ns.acme.com/bw/palette/signaltools
  provider  ACME Corp

Activities (1):
  SignalReceived     signalin schema=inline   in=0  out=2  fault=0

Shared resources (0):
  -

Generated bundles:
  design / model / runtime plugins + features (6 Eclipse projects)

Per activity:
  SignalReceived: signature, palette entry, SCR component, EventSource
```

Read the plan line: `in=0` (nothing feeds it), `out=2`, `fault=0`, and no
`advanced=` count — there is no Advanced-tab property, so no Advanced tab
will be generated. Six Eclipse projects will be generated: design, model
and runtime bundles plus their three feature projects.

## Step 3 - Generate

`generate` renders the Eclipse projects into `build/workspace/`. It does
not need BW:

```bash
./bin/palettekit generate -d examples/signalin-activity/palette.yaml -o examples/signalin-activity/build
```

Real output, trimmed:

```console
[palettekit] generated Studio help bundle com.acme.bw.signaltools.palette.signaltools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

What was generated:

- `<package>.palette.signaltools.design` — the Studio-side design bundle:
  palette registration, the General property section
  (`SignalReceivedGeneralSection.java` — and no Advanced section, because
  the descriptor declares no advanced property), and
  `schema/SignalReceivedSchema.xsd` with the `SignalReceivedOutput`
  element. In its `plugin.xml` the activity type carries only
  `type="Signalin"` — deliberately **without** `isEventSource="true"` and
  `canCreateInstance="true"`, which is what a starter gets — with ID
  `bw.signaltools.signalreceived`.
- `<package>.palette.signaltools.model` — the EMF model bundle holding the
  activity's `signalName` property with its default. Its ecore marks the
  activitytype as `Signal-In` (a starter's ecore says `Process Starter`).
- `<package>.palette.signaltools.runtime` — the runtime bundle. PaletteKit
  generates `SignalReceivedActivityBase.java` (lifecycle + `emit(...)`)
  and `SignalReceivedOutput.java` (the typed signal bean). Your class,
  `SignalReceivedEventSource.java`, is copied in from `logic/` with its
  package line kept in sync.
- Three `*.feature` projects and a generated help bundle, so the palette
  can be installed as one unit.

Files that are **yours**: `palette.yaml` and
`logic/SignalReceivedEventSource.java`. Everything under `build/` is
generated and safe to delete.

## Step 4 - Write the activity logic

Open `logic/SignalReceivedEventSource.java`. This example ships a
filled-in demo implementation, not a TODO stub, so the demo process does
something observable. The class extends the generated
`SignalReceivedActivityBase`; the base owns the BW lifecycle (`init`,
`start`, `stop`, `destroy`) and calls your hooks — exactly as for a
starter. You implement:

- `onStart()` — called when BW starts the event source. The demo starts a
  daemon thread (`signalreceived-demo`) and returns immediately.
- `emit(output)` — fires one signal. The base encodes the typed
  `SignalReceivedOutput` bean and hands it to BW as an event. In a real
  palette, BW then matches it against waiting process instances by
  correlation (Step 8 shows the demo wiring that makes the match). Every
  required output field must be set first, or `emit` raises
  `IllegalStateException`.
- `onStop()` / `onDestroy()` — interrupt the worker thread so shutdown is
  prompt instead of waiting out a sleep.

The parts that matter:

```java
@Override
protected void onStart() throws ActivityLifecycleFault {
    log("SignalReceived demo: started, first signal in about 3 seconds");
    Thread thread = new Thread(this::emitDemoSignals, "signalreceived-demo");
    thread.setDaemon(true);
    worker = thread;
    thread.start();
}

private void emitDemoSignal() {
    try {
        final SignalReceivedOutput output = new SignalReceivedOutput();
        output.setSignalId("demo-signal-1");
        final String signalName = activityConfig == null ? null
                : activityConfig.getSignalName();
        output.setPayload(signalName == null ? "" : signalName);
        emit(output);
        log("SignalReceived demo: signal emitted (signalId=demo-signal-1, payload="
                + output.getPayload() + ")");
    } catch (RuntimeException e) {
        log("SignalReceived demo: failed to emit signal: " + e.getMessage());
    }
}
```

- The worker waits about 3 seconds (polling `isStarted()` in short sleeps,
  so a stop is noticed promptly), emits one demo signal, then repeats
  every about 10 seconds while started.
- `activityConfig.getSignalName()` is the **Signal Name** property from the
  General tab (default `order-received`). The engine injects it; the
  `@Property public SignalReceived activityConfig;` field must stay in
  your class. It becomes the signal's `payload`, so changing the property
  in Studio changes what the waiting process receives.
- `emit(output)` needs no correlation-key argument. In the generated demo
  a property alias supplies the constant correlation key `"true"` for
  every emitted event (Step 8), so the plain emit is enough. In a real
  palette with per-signal keys, the alias/correlation definition in the
  *process* — not this Java call — decides which waiting instance wakes.
- Failures are caught and logged, not thrown as faults: an event source
  has no fault channel. The `log(...)` helper uses BW's activity logger
  through `eventSourceContext` when the engine provides one and falls
  back to stdout otherwise.
- There is no `processContext()` here: that accessor belongs to sync/async
  activities for a running job. The Signal-In's own lifecycle runs outside
  any process instance; the waiting instance gets its context from the
  activities after the Signal-In, not from this class.

A real implementation replaces the demo thread with a subscription to the
external system that produces the signal (a payment callback, a queue
message): connect in `onStart()`, and for every incoming signal fill a
`SignalReceivedOutput` and call `emit(output)`. Close the subscription in
`onStop()` and emit only while `isStarted()`.

## Step 5 - Build

`build` runs `generate`, then compiles everything against your BW
installation, jars the bundles, publishes a p2 repository and assembles the
installable palette under `build/dist/`. `--no-install` stops before
anything is copied into BW or Studio:

```bash
./bin/palettekit build -d examples/signalin-activity/palette.yaml -o examples/signalin-activity/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar timestamps differ per build):

```console
[palettekit] rendering Signal Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.signaltools.palette.signaltools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.signaltools.palette.signaltools.model (cached 0cf10b4e22295531)
[palettekit] javac com.acme.bw.signaltools.palette.signaltools.model (11 files)
[palettekit] javac com.acme.bw.signaltools.palette.signaltools.design (5 files)
[palettekit] javac com.acme.bw.signaltools.palette.signaltools.runtime (12 files)
[palettekit] jar com.acme.bw.signaltools.palette.signaltools.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.signaltools.palette.signaltools.help_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.signaltools.palette.signaltools.model_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.signaltools.palette.signaltools.model_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.signaltools.palette.signaltools.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.signaltools.palette.signaltools.design.feature
[palettekit] feature com.acme.bw.signaltools.palette.signaltools.model.feature
[palettekit] feature com.acme.bw.signaltools.palette.signaltools.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] wrote 8 documentation file(s) to <workdir>/build/dist/palette/1.0.0/doc
[palettekit] demo archive <workdir>/build/dist/SignalTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

What the build checks: the rendered workspace is internally consistent
("workspace verification"), the model is EMF-generated and compiled, every
Java file — including yours in `logic/` — compiles against BW's JDK
("javac" per bundle; the design bundle has 5 files here, one fewer than a
palette with an Advanced tab), and the assembled palette passes
verification before it is written to `build/dist/palette/1.0.0/`. `build`
also writes `build/dist/SignalTools-1.0.0.zip`, the shareable package. A
`Note:` line from the compiler about generated code is an advisory, not an
error.

## Step 6 - Install

!!! warning "Not run by the author of this guide"
    The commands in this step change your BW installation. They are
    documented here from the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#pipeline-stages)
    and were not run while writing this page. Run them when you are ready
    to see the palette in Studio.

**Close Business Studio first.** Installing while Studio is open can leave
it with a half-read palette. Then run:

```bash
./bin/palettekit install -d examples/signalin-activity/palette.yaml -o examples/signalin-activity/build --bw-home "$BW_HOME"
```

A successful install copies the palette into
`$BW_HOME/bw/palettes/signaltools/1.0.0/`, writes the link file BW reads
at startup, p2-installs the design bundles into Studio and refreshes the
launch configuration. **Restart Business Studio afterwards.** To verify
the palette landed, expand the **Signal Tools** drawer in the palette view
of a process and look for `SignalReceived` (Step 7). For the full
checklist when the drawer does not appear, see
[FAQ — Palette not visible in Studio after install](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install).

## Step 7 - Use it in BusinessWorks Studio

!!! note "Not verified by the author of this guide"
    The Studio clicks below follow the
    [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio)
    and the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio).
    The generated demo's headless-engine run is documented as verified;
    a Studio GUI rerun of the rebuilt palette was not part of that
    verification.

The process shape is always: something starts the process, the process
reaches the Signal-In, waits, and continues after it. The generated demo
(Step 8) builds exactly that shape for you — **Timer → SignalReceived** —
including the wiring a hand-built process needs. If you build your own
process in Studio instead, you must reproduce that wiring; the steps below
say what it consists of.

1. Use the generated demo (Step 8) or create/open a BW application and a
   process in Studio.
2. In the palette view, expand the **Signal Tools** drawer.
   `SignalReceived` is listed there.
3. Put a real process starter first (for example the built-in Timer), then
   drag `SignalReceived` after it. Do **not** put the Signal-In first: it
   has no Input tab and cannot start a process — nothing would ever reach
   it. Its tabs are General and Output; there is no Advanced tab.
4. On the General tab, set **Signal Name** (default `order-received`).
   The demo logic copies this value into the signal's `payload`.
5. Make sure the process uses the correlation wiring the engine needs:
   - the process is configured for **Single AppNode** activation
     (`scalable="false"`), so the waiting instance stays on one node;
   - the Signal-In carries a **Conversation** correlation whose key is the
     constant `"true"`;
   - the process declares the Conversation correlation set with a `Key`
     property, and a property alias extracts `"true"` from the
     `SignalReceivedOutput` element, so every emitted demo signal matches
     the waiting instance.
   The headless designer does not write this wiring (Studio does);
   PaletteKit's demo generation adds it to the generated `.bwp` for you
   (Step 8). Hand-wiring a process without it faults at runtime — see
   Troubleshooting.
6. Add an activity after the Signal-In (for example a Log activity) and
   map the Signal-In's Output fields (`signalId`, `payload`) into it.
7. Run the application: right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
8. The Timer starts one process instance; it reaches `SignalReceived` and
   waits. About 3 seconds after the event source starts, the demo logic
   emits `signalId` = `demo-signal-1` with `payload` = your Signal Name
   value, the instance wakes, and the following activity runs with that
   data. The emit repeats every about 10 seconds until the application is
   stopped; later emits find no waiting instance in this simple demo.

Known gotcha: after installing a new palette, a run can report a missing
bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`).
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again so Studio creates a fresh one against the
new palette.

## Step 8 - Generate and run a demo application (optional)

This descriptor declares no `demo.appDir`. PaletteKit can create the demo
application with BW's headless designer (`bwdesign`). A Signal-In is not a
process starter, so PaletteKit inserts a **Timer** as the starter, puts
`SignalReceived` after it, and — because it is a Signal-In — also writes
the wiring described in Step 7 into the generated process: Single AppNode
activation (`scalable="false"`), the Conversation correlation with
constant key `"true"`, the process-level `correlationSets` declaration of
the Conversation set (property `Key`), a WSDL definition registering that
property, and a `propertyAlias` extracting `"true"` from the
`SignalReceivedOutput` element. Without the set, the BW 6.13 engine
faults at the Signal-In with `Parameter 'uri' cannot be null`; without
the alias, an emitted event never matches the waiting instance. That is
also why the plain `emit(output)` in Step 4 is enough.

The palette must already be installed (Step 6) so the headless designer
can resolve the `SignalReceived` activity type.

!!! warning "Not run by the author of this guide"
    `test --generate-demo` drives BW's headless designer and was not run
    while writing this page. The same demo shape is documented as verified
    on the BW 6.13 headless engine (its process completes past the
    Signal-In, and a temporary Log-after-Signal-In variant logged its
    completion line); the Studio GUI run itself was not re-verified.
    Mechanics below follow
    [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

```bash
./bin/palettekit test -d examples/signalin-activity/palette.yaml -o examples/signalin-activity/build --bw-home "$BW_HOME" --generate-demo
```

The generated application (`SignalToolsDemo`: a BW module plus a
`.application` project, with `Timer -> SignalReceived` in the main
process) lands in `examples/signalin-activity/build/demo-bwapp/` by
default. Import both projects into Studio (*File > Import > General >
Existing Projects into Workspace*), open the process, and run the
`.application` project as in Step 7. Expected result: the Timer starts the
process, the Signal-In waits, and about 3 seconds after startup the first
demo signal arrives (`signalId` `demo-signal-1`, `payload`
`order-received` by default) and the process continues past it. The
`signal emitted` log line repeats every about 10 seconds until the
application is stopped. No `.bwt` test is created by `--generate-demo`.

## Try it yourself

1. **Change the signal payload.** Set **Signal Name** to `payment-received`
   on the activity (or change its default in `palette.yaml` and rebuild).
   Expect: the `signal emitted` log line and the downstream activity show
   `payload` = `payment-received` instead of `order-received`.
2. **Make the first signal later.** Change `FIRST_DELAY_MS` from `3000L`
   to `15000L` in `logic/SignalReceivedEventSource.java` and rebuild.
   Expect: the process waits visibly longer at the Signal-In before
   continuing; the repeat interval is unchanged.
3. **Add an output field.** Add a third `output:` field (for example
   `source`, string) to `palette.yaml`. Expect: the `SignalReceivedSchema.xsd`
   and the typed bean gain the field; if your logic does not set it, the
   build still passes but `emit` raises `IllegalStateException` at runtime
   and the log shows `failed to emit signal` — set it before emitting.
4. **Read the process after the wait.** Put a Log activity after the
   Signal-In in the demo process and map `signalId`/`payload` into its
   message. Expect: exactly one completion log per waiting instance, when
   the matching signal arrives.
5. **Try it as a starter.** In a scratch process, put `SignalReceived`
   first with no Timer before it. Expect: nothing ever starts that process
   — a Signal-In waits to be *reached*; it cannot create an instance.
   (Compare the
   [Starter Only example](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/starter-only/),
   whose whole job is creating instances.)

After each change: `validate`, `generate`, `build --no-install`, verify,
then install and restart Studio before you judge the result in the GUI.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `VALID` never prints; a parser error instead | A YAML mistake in `palette.yaml` (indentation, unknown key) | Read the error line, fix the descriptor, re-run `validate`. The designer (`palettekit ui`) refuses to save an invalid descriptor and shows the same error. |
| Build stops with a BW/JDK error | `BW_HOME` is unset or points at the wrong folder | Set `BW_HOME` as in *Before you start* and pass `--bw-home "$BW_HOME"`. `validate`/`plan`/`generate` work without BW; `build` does not. |
| The **Signal Tools** drawer is missing in Studio | Studio was open during install, was not restarted, or the Studio p2 step did not run | Close Studio, re-run plain `install` (not `--no-studio`), restart Studio, then check with `palettekit doctor --bw-home "$BW_HOME"`. Full list: [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install). |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | The saved BWApplication run configuration predates this palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again to create a fresh one. |
| Engine faults at the Signal-In with `Parameter 'uri' cannot be null` | The process has the correlation element but no correlation set declaring it | Use the generated demo (Step 8), which writes the Conversation set, the `Key` property and the alias; or add the same wiring in Studio. The correlation element alone is not runnable. |
| Signals are emitted (log lines appear) but the process never continues | No correlation match: the alias/set wiring is missing, or the process is not Single AppNode | Regenerate the demo (Step 8) so the Conversation correlation, `Key` property and `propertyAlias` extracting `"true"` from `SignalReceivedOutput` are present, and activation is Single AppNode (`scalable="false"`). |
| Nothing starts at all | `SignalReceived` was placed first, with no starter before it | A Signal-In is not a process starter. Put a Timer (or another starter) before it, as the generated demo does. |
| Processes pile up waiting forever | Signals arrive but never match any waiting instance (no process reaches the Signal-In, or the key differs) | Check that a process instance actually reaches the Signal-In, and that the emitted signal's correlation key matches the waiting instance's key. In the demo the constant key `"true"` on both sides is what matches. |
| `failed to emit signal` in the log | A required output field (`signalId`/`payload`) was unset when `emit` was called | Set every required field on `SignalReceivedOutput` before `emit(output)` on every path. |

## Next steps

- [Starter Only](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/starter-only/) —
  the same event-source runtime, but creating a new process instance per
  event instead of waking a waiting one.
- [Async Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/async-activity/) —
  pausing and resuming with a job completion instead of a signal.
- [SDK Palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sdk-palette/) —
  starter, sync, async and Signal-In shapes together in one palette.
- [Support matrix](https://mpandav-tibco.github.io/bw6-plugin-sdk/support-matrix/) —
  what is build-verified, engine-verified and still unverified in Studio,
  including the Signal-In correlation notes summarised above.
