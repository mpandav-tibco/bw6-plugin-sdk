# Starter Only

You will build the smallest possible PaletteKit palette: one activity that
**starts** BusinessWorks processes. The activity is called `WatchEvents`. It
has no input. When your Java code says "an event happened", PaletteKit starts
a new process instance and hands it the event data as the process output.
By the end you will have validated, generated, built and checked a real
palette, and you will know how a process starter differs from a normal
activity that sits in the middle of a process.

## Use case

A warehouse receives orders from an external system. The moment an order
arrives, a BW process should start and handle that one order: check stock,
reserve items, print a label. Nobody presses a button and no other activity
calls the process. Something outside BW has to ring the bell.

That bell is a **process starter** (also called an event source). BW
applications sit idle until a starter fires. Each firing creates one new
process instance — one run of the process — with the event data as its first
output. This example's `WatchEvents` starter pretends to watch an event
stream named `orders`. In a real palette your code would subscribe to the
real system (a queue, a webhook, a polling endpoint) and fire one event per
message it receives.

## What you will learn

- `kind: starter` — an event-source activity with no input schema:
  [Descriptor reference — Kinds](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#kinds)
- The `palette:` block (name, package, displayName, namespace):
  [Descriptor reference — palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- Activity `properties`, including a property on the Advanced tab (`tab: advanced`):
  [Descriptor reference — Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- Output fields and why a starter declares a `fault:` list it cannot send:
  [Descriptor reference — Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- The event-source lifecycle (`onStart`, `emit(...)`, `isStarted()`):
  [Writing activity logic — A starter activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#a-starter-activity-event-source)
- What `validate`, `plan`, `generate` and `build --no-install` do:
  [CLI reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/CLI/)

## Before you start

You need:

- **TIBCO BusinessWorks 6 and Business Studio.** This example was verified
  with BW 6.13; BW 6.12 works the same way for these steps.
- **Python 3.10 or newer**, used by the `palettekit` command-line tool.
- About **30 minutes** the first time you follow this page.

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
examples/starter-only/
  palette.yaml                            the descriptor — you edit this
  README.md                               this guide
  logic/
    WatchEventsEventSource.java           your Java logic — you edit this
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
- **Process starter** — the first activity of a process. It does not run
  because another activity called it; it runs when an outside event happens.
- **Process instance** — one run of a process, started by one event.
- **Module property** — a value stored in the BW module instead of typed
  into each activity. Activity properties can be bound to one (the small
  module-property icon next to the field in Studio).

This is the whole descriptor, `palette.yaml`:

```yaml
palette:
  name: EventWatcher
  displayName: Event Watcher
  package: com.acme.bw.eventwatcher
  namespace: http://ns.acme.com/bw/palette/eventwatcher
  version: 1.0.0
  provider: ACME Corp

activities:
  - name: WatchEvents
    kind: starter
    schema: inline
    description: Watches an event stream and starts a process for every event.
    properties:
      - { name: eventName, label: Event Name, default: "orders" }
      - { name: correlationKey, label: Correlation Key, tab: advanced, tooltip: "Optional field used to correlate process instances." }
    output:
      - { name: eventId, type: string }
      - { name: payload, type: string }
      - { name: receivedAt, type: datetime }
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: errorMessage, type: string, optional: true }
```

Chunk by chunk:

- `palette.name: EventWatcher` — the palette's machine name. It becomes
  part of the activity ID (`bw.eventwatcher.watchevents`) and of class
  names. `displayName: Event Watcher` is the human label on the Studio
  drawer. `package` becomes the Java package and the Eclipse bundle names.
  `namespace` is the XML namespace of the generated schemas. `version` and
  `provider` end up in the bundle metadata Studio shows.
- `activities[].name: WatchEvents` — the activity type name. It prefixes
  everything generated: the `WatchEventsOutput` schema element, the
  `WatchEventsEventSource` Java class, the icons.
- `kind: starter` — the most important line in this example. A starter is
  an event source, not a step in the middle of a process. Compare the three
  shapes:

  ```text
  sync activity     process -> activity -> process        (waits for the call)
  async activity    process -> activity ... later ... -> process resumes
  starter           EVENT -> activity -> new process instance
  ```

  A sync activity is called by a running process and returns a result. A
  starter is called by nobody. It sits at the left edge of the process,
  waits for the outside world, and each event creates a process instance.
- `schema: inline` — input/output/fault fields are fixed in this file.
  There is no Input/Output Editor: the user cannot reshape the schema per
  activity instance in Studio.
- `description` — the tooltip text for the activity in the palette drawer.
- `properties:` — fields on the activity's property tabs in Studio.
  `eventName` appears on the **General** tab with default `orders`.
  `correlationKey` has `tab: advanced`, so it appears on the **Advanced**
  tab instead. Because at least one property declares `tab: advanced`, an
  Advanced tab is generated at all; without one, none is shown. In your
  Java code both are read through `activityConfig` (Step 4).
- `output:` — the event payload. There is **no `input:` list**: a starter
  receives nothing from a process, because no process exists yet when it
  fires. Each event becomes a `WatchEventsOutput` element with `eventId`,
  `payload` and `receivedAt`, and that element is the new process
  instance's starting data.
- `fault:` — listed for completeness. It generates a `WatchEventsFault`
  schema element, but a starter **cannot send a fault**: there is no
  waiting process to fault. Problems in starter logic belong in the log
  (Step 4 shows how).

No `sharedResources:` and no `demo:` block — this palette is deliberately
the smallest useful shape: one activity, two properties, three output
fields.

## Step 2 - Validate and plan

`validate` parses the descriptor and checks it. `plan` prints what would be
generated, without writing anything. Neither needs BW installed:

```bash
./bin/palettekit validate -d examples/starter-only/palette.yaml
./bin/palettekit plan -d examples/starter-only/palette.yaml
```

Real output (captured from this example):

```console
[palettekit] VALID: EventWatcher 1.0.0 (1 activities, 0 shared resources)
Event Watcher 1.0.0
  package   com.acme.bw.eventwatcher
  namespace http://ns.acme.com/bw/palette/eventwatcher
  provider  ACME Corp

Activities (1):
  WatchEvents        starter  schema=inline   in=0  out=3  fault=2 advanced=1

Shared resources (0):
  -

Generated bundles:
  design / model / runtime plugins + features (6 Eclipse projects)

Per activity:
  WatchEvents: signature, palette entry, SCR component, EventSource
```

Read the plan line carefully: `in=0` (a starter has no input), `out=3`,
`fault=2`, `advanced=1` (one property on the Advanced tab). Six Eclipse
projects will be generated: design, model and runtime bundles plus their
three feature projects.

## Step 3 - Generate

`generate` renders the Eclipse projects into `build/workspace/`. It does
not need BW:

```bash
./bin/palettekit generate -d examples/starter-only/palette.yaml -o examples/starter-only/build
```

Real output, trimmed:

```console
[palettekit] generated Studio help bundle com.acme.bw.eventwatcher.palette.eventwatcher.help
[palettekit] projects rendered at <workdir>/build/workspace
```

What was generated:

- `<package>.palette.eventwatcher.design` — the Studio-side design bundle:
  palette registration, the General and Advanced property sections
  (`WatchEventsGeneralSection.java`, `WatchEventsAdvancedSection.java`),
  and `schema/WatchEventsSchema.xsd` with the `WatchEventsOutput` (and
  `WatchEventsFault`) elements from Step 1. In its `plugin.xml` the
  activity type reads `isEventSource="true" canCreateInstance="true"
  type="Starter"` with ID `bw.eventwatcher.watchevents` — that
  registration is what makes Studio treat it as a process starter.
- `<package>.palette.eventwatcher.model` — the EMF model bundle holding the
  activity's properties (`eventName`, `correlationKey`) with their
  defaults. Its ecore marks the activitytype as `Process Starter`.
- `<package>.palette.eventwatcher.runtime` — the runtime bundle. PaletteKit
  generates `WatchEventsActivityBase.java` (lifecycle + `emit(...)`) and
  `WatchEventsOutput.java` (the typed event bean). Your class,
  `WatchEventsEventSource.java`, is copied in from `logic/` with its
  package line kept in sync.
- Three `*.feature` projects and a generated help bundle, so the palette
  can be installed as one unit.

Files that are **yours**: `palette.yaml` and `logic/WatchEventsEventSource.java`.
Everything under `build/` is generated and safe to delete.

## Step 4 - Write the activity logic

Open `logic/WatchEventsEventSource.java`. This example ships a filled-in
demo implementation, not a TODO stub, so a demo process does something
observable. The class extends the generated `WatchEventsActivityBase`; the
base owns the BW lifecycle (`init`, `start`, `stop`, `destroy`) and calls
your hooks. You implement three things:

- `onStart()` — called when BW starts the event source. The demo starts a
  daemon thread (`watchevents-demo`) and returns immediately. Poll
  `isStarted()` while producing events so a stop is noticed promptly.
- `emit(output)` — the one way to fire an event. It encodes the typed
  `WatchEventsOutput` bean and starts one process instance with it. Every
  required output field must be set first, or `emit` raises
  `IllegalStateException`.
- `onStop()` / `onDestroy()` — interrupt the worker thread so shutdown is
  prompt instead of waiting out a sleep.

The parts that matter:

```java
@Override
protected void onStart() throws ActivityLifecycleFault {
    log("WatchEvents demo: started, first event in about 2 seconds");
    Thread thread = new Thread(this::emitDemoEvents, "watchevents-demo");
    thread.setDaemon(true);
    worker = thread;
    thread.start();
}

private void emitDemoEvent() {
    try {
        final WatchEventsOutput output = new WatchEventsOutput();
        output.setEventId("demo-event-" + (++eventCounter));
        final String eventName = activityConfig == null ? null
                : activityConfig.getEventName();
        output.setPayload(eventName == null || eventName.isEmpty() ? "orders" : eventName);
        output.setReceivedAt(LocalDateTime.now().toString());
        emit(output);
        log("WatchEvents demo: event emitted (eventId=" + output.getEventId()
                + ", payload=" + output.getPayload() + ")");
    } catch (RuntimeException e) {
        log("WatchEvents demo: failed to emit event: " + e.getMessage());
    }
}
```

- `activityConfig.getEventName()` is the **Event Name** property from the
  General tab. The engine injects it; the `@Property public WatchEvents
  activityConfig;` field must stay in your class. `getCorrelationKey()`
  reads the Advanced-tab property the same way. This demo logic does not
  use `correlationKey` for anything — a starter creates a fresh instance
  per event, so there is nothing to match against.
- The worker waits about 2 seconds, emits `demo-event-1`, then emits again
  every about 10 seconds while `isStarted()` is true. Each emit starts a
  new process instance with `payload` set to the Event Name value.
- Failures are caught and logged, not thrown as faults: an event source
  has no fault channel (Step 1). The `log(...)` helper uses BW's activity
  logger through `eventSourceContext` when the engine provides one and
  falls back to stdout otherwise, so the demo is visible either way.
- There is no `processContext()` here. That accessor exists on sync/async
  activities for the job that is currently running. A starter runs
  *before* any process instance exists, so the equivalent handle is the
  inherited `eventSourceContext` field.

A real implementation replaces the demo thread with a subscription to the
actual system: connect in `onStart()`, and for every incoming message fill
a `WatchEventsOutput` and call `emit(output)`. Keep the stop behaviour —
interrupt or close the connection in `onStop()` — and keep producing events
only while `isStarted()`.

## Step 5 - Build

`build` runs `generate`, then compiles everything against your BW
installation, jars the bundles, publishes a p2 repository and assembles the
installable palette under `build/dist/`. `--no-install` stops before
anything is copied into BW or Studio:

```bash
./bin/palettekit build -d examples/starter-only/palette.yaml -o examples/starter-only/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar timestamps differ per build):

```console
[palettekit] rendering Event Watcher 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.eventwatcher.palette.eventwatcher.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.eventwatcher.palette.eventwatcher.model (cached 30970a2e5b859c9c)
[palettekit] javac com.acme.bw.eventwatcher.palette.eventwatcher.model (11 files)
[palettekit] javac com.acme.bw.eventwatcher.palette.eventwatcher.design (6 files)
[palettekit] javac com.acme.bw.eventwatcher.palette.eventwatcher.runtime (12 files)
[palettekit] jar com.acme.bw.eventwatcher.palette.eventwatcher.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.eventwatcher.palette.eventwatcher.help_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.eventwatcher.palette.eventwatcher.model_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.eventwatcher.palette.eventwatcher.model_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.eventwatcher.palette.eventwatcher.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.eventwatcher.palette.eventwatcher.design.feature
[palettekit] feature com.acme.bw.eventwatcher.palette.eventwatcher.model.feature
[palettekit] feature com.acme.bw.eventwatcher.palette.eventwatcher.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] wrote 8 documentation file(s) to <workdir>/build/dist/palette/1.0.0/doc
[palettekit] demo archive <workdir>/build/dist/EventWatcher-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

What the build checks: the rendered workspace is internally consistent
("workspace verification"), the model is EMF-generated and compiled, every
Java file — including yours in `logic/` — compiles against BW's JDK
("javac" per bundle), and the assembled palette passes verification before
it is written to `build/dist/palette/1.0.0/`. `build` also writes
`build/dist/EventWatcher-1.0.0.zip`, the shareable package. A `Note:` line
from the compiler about generated code is an advisory, not an error.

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
./bin/palettekit install -d examples/starter-only/palette.yaml -o examples/starter-only/build --bw-home "$BW_HOME"
```

A successful install copies the palette into
`$BW_HOME/bw/palettes/eventwatcher/1.0.0/`, writes the link file BW reads
at startup, p2-installs the design bundles into Studio and refreshes the
launch configuration. **Restart Business Studio afterwards.** To verify
the palette landed, expand the **Event Watcher** drawer in the palette
view of a process and look for `WatchEvents` (Step 7). For the full
checklist when the drawer does not appear, see
[FAQ — Palette not visible in Studio after install](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install).

## Step 7 - Use it in BusinessWorks Studio

!!! note "Not verified by the author of this guide"
    The Studio clicks below follow the
    [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio)
    and the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio).
    The author verified validate/plan/generate/build only; the Studio
    steps were not clicked through for this guide.

1. Create (or open) a BW application and a process in Studio.
2. In the palette view, expand the **Event Watcher** drawer. `WatchEvents`
   is listed there.
3. Drag `WatchEvents` into the process as the **first** activity. A starter
   can only be the first activity — it has no Input tab, because nothing
   feeds it. Its tabs are General, Advanced and Output.
4. On the General tab, set **Event Name** (default `orders`). On the
   Advanced tab you will find **Correlation Key**. Leave both for now.
5. Add a Log activity (or any activity) after the starter and map the
   starter's Output fields (`eventId`, `payload`, `receivedAt`) into it.
   The output becomes the new process instance's starting data.
6. Run the application: right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
7. The demo logic emits its first event about 2 seconds after the event
   source starts, then one every about 10 seconds. Each one starts a
   process instance. Change **Event Name**, run again, and the `payload`
   changes with it.

Known gotcha: after installing a new palette, a run can report a missing
bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`).
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again so Studio creates a fresh one against the
new palette.

## Step 8 - Generate and run a demo application (optional)

This descriptor declares no `demo.appDir`, but you can let PaletteKit
create a demo application with BW's headless designer. Because
`WatchEvents` is a starter, the generated process starts with `WatchEvents`
itself — no Timer is inserted. The palette must already be installed
(Step 6) so the designer can resolve the activity type.

!!! warning "Not run by the author of this guide"
    `test --generate-demo` drives BW's headless designer and was not run
    while writing this page. Mechanics below follow
    [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

```bash
./bin/palettekit test -d examples/starter-only/palette.yaml -o examples/starter-only/build --bw-home "$BW_HOME" --generate-demo
```

The generated application (a BW module plus an `.application` project)
lands in `examples/starter-only/build/demo-bwapp/` by default. Import both
projects into Studio (*File > Import > General > Existing Projects into
Workspace*), open the process, and run the `.application` project as in
Step 7. Expected result: the process starts itself — one instance per
demo event, about 2 seconds after startup and then every about 10
seconds — with `payload` equal to the Event Name property. No `.bwt` test
is created by `--generate-demo`.

## Try it yourself

1. **Rename the event.** Change the `eventName` default in `palette.yaml`
   from `orders` to `shipments`, re-run validate/generate/build, reinstall,
   and run. Expect: the General tab shows the new default and each demo
   event's `payload` is `shipments`.
2. **Add a property.** Add a third property on the General tab (for example
   a `sourceSystem` text property). Expect: it appears in Studio, and
   `activityConfig.getSourceSystem()` is available in your logic after
   rebuild. The compiler tells you exactly which lines need updating.
3. **Break `emit` on purpose.** Comment out the `output.setPayload(...)`
   line in `logic/WatchEventsEventSource.java` and rebuild. Expect: the
   build still passes, but at runtime the log shows
   `WatchEvents demo: failed to emit event: ...` because a required output
   field is unset, and no process instance starts.
4. **Slow the demo down.** Change `REPEAT_MS` from `10000L` to `30000L`.
   Expect: events arrive every about 30 seconds instead of 10. This is
   the knob you would remove when wiring a real subscription.
5. **Use the Advanced tab.** Read `activityConfig.getCorrelationKey()` in
   `emitDemoEvent()` and append it to the payload when set. Expect: with
   Correlation Key left empty nothing changes; with a value set, the
   payload carries it.

After each change: `validate`, `generate`, `build --no-install`, verify,
then install and restart Studio before you judge the result in the GUI.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `VALID` never prints; a parser error instead | A YAML mistake in `palette.yaml` (indentation, unknown key) | Read the error line, fix the descriptor, re-run `validate`. The designer (`palettekit ui`) refuses to save an invalid descriptor and shows the same error. |
| Build stops with a BW/JDK error | `BW_HOME` is unset or points at the wrong folder | Set `BW_HOME` as in *Before you start* and pass `--bw-home "$BW_HOME"`. `validate`/`plan`/`generate` work without BW; `build` does not. |
| The **Event Watcher** drawer is missing in Studio | Studio was open during install, was not restarted, or the Studio p2 step did not run | Close Studio, re-run plain `install` (not `--no-studio`), restart Studio, then check with `palettekit doctor --bw-home "$BW_HOME"`. Full list: [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install). |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | The saved BWApplication run configuration predates this palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again to create a fresh one. |
| No process instances start | The starter is not the first activity, or `emit(...)` is never reached | Keep `WatchEvents` first in the process. In the engine/Studio console look for the demo's `event emitted` line; if instead you see `failed to emit event`, a required output field is unset — set `eventId`, `payload` and `receivedAt` before every `emit`. |
| Events keep starting processes after you stop the application | The demo thread was not interrupted | `onStop()` interrupts the worker; if you rewrote the loop, make sure it polls `isStarted()` and exits. A real subscription should be closed in `onStop()`. |
| Palette still shows old behaviour after a rebuild | p2 keys by version; Studio is still running the old bundle | Rebuild (a new timestamp qualifier is generated), reinstall, and restart Studio. |

## Next steps

- [Async Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/async-activity/) —
  the opposite shape: an activity in the middle of a process that finishes
  later and resumes the process when it is done.
- [Signal-In Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/signalin-activity/) —
  same event-source runtime as this starter, but it waits *inside* a
  running process instead of starting one.
- [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/) —
  palette, activity, starter, shared resource and build-vs-install in one
  page.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/) and
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/) —
  every descriptor key and the logic boundary in full.
