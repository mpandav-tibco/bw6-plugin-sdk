# Async Activity

You will build a palette with one **asynchronous** activity, `SubmitJob`.
Unlike a normal synchronous activity — which is called, does its work, and
returns a result before the process moves on — an async activity starts
work, hands control back immediately, and lets the process resume later
when the work finishes. By the end you will know when each shape is the
right one, how `complete`, `setPending` and `postExecute` fit together, and
how to fill in this example's logic so a demo process gets a real result
back.

## Use case

An order process asks an external system to generate an invoice. The
external system accepts the request and answers "done" minutes later —
there is no result to return yet. If the activity blocked waiting,
one engine thread would sit idle for minutes per order.

`SubmitJob` models that call. The process maps the order data into the
activity's input (`jobPayload`). The activity submits the job and returns
right away; BW parks the process instance. When the job finishes, the
activity signals BW, the process wakes up, and the next activity receives
`jobId` and `result`. A synchronous activity cannot do this: it must
produce its output before it returns, so the process thread waits the
whole time.

```text
sync activity     process -> activity -> process        (thread waits)
async activity    process -> activity - - - later - - -> process resumes
starter           EVENT -> activity -> new process instance
```

## What you will learn

- `kind: async` — start work now, finish later:
  [Descriptor reference — Kinds](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#kinds)
- The `palette:` block (name, package, displayName, namespace):
  [Descriptor reference — palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- Activity `properties`, including `tab: advanced` and an `int` property:
  [Descriptor reference — Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- Input, output and fault schemas for a mid-process activity:
  [Descriptor reference — Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- The async contract: `start(input, job)`, `job.complete(...)`,
  `job.setPending(...)`, `job.fail(...)`, and who owns `postExecute`:
  [Writing activity logic — An async activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#an-async-activity)
- `processContext()` inside `start(...)`, and why it is `null` on the
  thread that completes a parked job:
  [Writing activity logic — The process context](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#the-process-context-sync-and-async-activities)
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
  or the [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/)
  first, so `validate` → `generate` → `build` are not all new at once.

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
examples/async-activity/
  palette.yaml                            the descriptor — you edit this
  README.md                               this guide
  logic/
    SubmitJobAsynchronousActivity.java    your Java logic — you edit this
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
- **Job** — one invocation of an async activity. The process is parked
  until the job completes or fails. Think of the job as a claim ticket:
  `complete` redeems it with a result, `fail` redeems it with an error.
- **Process instance** — one run of a process.

This is the whole descriptor, `palette.yaml`:

```yaml
palette:
  name: AsyncTools
  displayName: Async Tools
  package: com.acme.bw.asynctools
  namespace: http://ns.acme.com/bw/palette/asynctools
  version: 1.0.0
  provider: ACME Corp

activities:
  - name: SubmitJob
    kind: async
    schema: inline
    description: Submits a long-running job and resumes when it completes.
    properties:
      - { name: pollIntervalMs, label: Poll Interval (ms), type: int, default: "1000" }
      - { name: timeoutSec, label: Timeout (s), type: int, default: "60", tab: advanced }
    input:
      - { name: jobPayload, type: string }
    output:
      - { name: jobId, type: string }
      - { name: result, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: errorMessage, type: string, optional: true }
```

Chunk by chunk:

- `palette.name: AsyncTools` — the palette's machine name. It becomes part
  of the activity ID (`bw.asynctools.submitjob`) and of class names.
  `displayName: Async Tools` is the human label on the Studio drawer.
  `package` becomes the Java package and the Eclipse bundle names.
  `namespace` is the XML namespace of the generated schemas. `version` and
  `provider` end up in the bundle metadata Studio shows.
- `activities[].name: SubmitJob` — the activity type name. It prefixes
  everything generated: the `SubmitJobInput`/`SubmitJobOutput`/
  `SubmitJobFault` schema elements and the Java classes.
- `kind: async` — the key line. An async activity is a normal mid-process
  activity with one difference: it may finish *after* `start` returns.
  The process does not wait on the calling thread; BW parks the instance
  and resumes it when the job completes. Contrast with a sync activity
  (must return output before returning) and a starter (Step 8's link;
  starts a process instead of sitting inside one).
- `schema: inline` — input/output/fault fields are fixed in this file.
  There is no Input/Output Editor tab for reshaping them per instance.
- `description` — the tooltip text for the activity in the palette drawer.
- `properties:` — fields on the activity's property tabs in Studio.
  `pollIntervalMs` appears on the **General** tab as a spinner with
  default `1000`; `timeoutSec` has `tab: advanced`, so it appears on the
  **Advanced** tab (default `60`). Because at least one property declares
  `tab: advanced`, an Advanced tab is generated at all. In your Java code
  both are read through `activityConfig.getPollIntervalMs()` and
  `activityConfig.getTimeoutSec()`.
- `input:` — what the process hands the activity: one required string,
  `jobPayload`.
- `output:` — what the next activity receives when the job completes:
  `jobId` and `result`, both required.
- `fault:` — the error payload. Both fields are `optional: true`
  (`minOccurs="0"` in the schema). When your logic fails the job with
  fault data, the process sees it in its error branch.

No `sharedResources:` and no `demo:` block — one activity, two properties,
one input, two outputs, one fault shape.

## Step 2 - Validate and plan

`validate` parses the descriptor and checks it. `plan` prints what would be
generated, without writing anything. Neither needs BW installed:

```bash
./bin/palettekit validate -d examples/async-activity/palette.yaml
./bin/palettekit plan -d examples/async-activity/palette.yaml
```

Real output (captured from this example):

```console
[palettekit] VALID: AsyncTools 1.0.0 (1 activities, 0 shared resources)
Async Tools 1.0.0
  package   com.acme.bw.asynctools
  namespace http://ns.acme.com/bw/palette/asynctools
  provider  ACME Corp

Activities (1):
  SubmitJob          async    schema=inline   in=1  out=2  fault=2 advanced=1

Shared resources (0):
  -

Generated bundles:
  design / model / runtime plugins + features (6 Eclipse projects)

Per activity:
  SubmitJob: signature, palette entry, SCR component, AsyncActivity
```

Read the plan line: `in=1`, `out=2`, `fault=2`, `advanced=1`. Six Eclipse
projects will be generated: design, model and runtime bundles plus their
three feature projects.

## Step 3 - Generate

`generate` renders the Eclipse projects into `build/workspace/`. It does
not need BW:

```bash
./bin/palettekit generate -d examples/async-activity/palette.yaml -o examples/async-activity/build
```

Real output, trimmed:

```console
[palettekit] generated Studio help bundle com.acme.bw.asynctools.palette.asynctools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

What was generated:

- `<package>.palette.asynctools.design` — the Studio-side design bundle:
  palette registration, the General and Advanced property sections
  (`SubmitJobGeneralSection.java`, `SubmitJobAdvancedSection.java`), and
  `schema/SubmitJobSchema.xsd` with `SubmitJobInput`, `SubmitJobOutput`
  and `SubmitJobFault`. In its `plugin.xml` the activity type is a
  standard (non-starter) type with ID `bw.asynctools.submitjob`; the
  ecore marks the activitytype as `Asynchronous`. Because the schema is
  `inline`, no Input/Output Editor sections are generated.
- `<package>.palette.asynctools.model` — the EMF model bundle holding the
  activity's properties (`pollIntervalMs`, `timeoutSec`) with their
  defaults.
- `<package>.palette.asynctools.runtime` — the runtime bundle. PaletteKit
  generates the typed plumbing: `SubmitJobActivityBase.java` (owns
  `execute`/`postExecute`/`cancel` and the `start(input, job)` contract),
  `SubmitJobJob.java` (the completion handle), and the typed beans
  `SubmitJobInput`, `SubmitJobOutput`, `SubmitJobFault` +
  `SubmitJobFaultException`. Your class,
  `SubmitJobAsynchronousActivity.java`, is copied in from `logic/` with its
  package line kept in sync. Note the shipped example class does not yet
  use the typed base — Step 4 explains both shapes.
- Three `*.feature` projects and a generated help bundle, so the palette
  can be installed as one unit.

Files that are **yours**: `palette.yaml` and
`logic/SubmitJobAsynchronousActivity.java`. Everything under `build/` is
generated and safe to delete.

## Step 4 - Write the activity logic

### What ships in this example

Open `logic/SubmitJobAsynchronousActivity.java`. The shipped file is an
older **raw-API scaffold**: it extends BW's `AsyncActivity` directly and
calls the controller itself. It is a stub, and it is worth reading once
because its method names are the plain-English version of the async
contract:

```java
@Override
public void execute(final N input, final ProcessContext<N> processContext,
                    final AsyncActivityController controller) throws ActivityFault, ActivityRetryableFault {
    try {
        // TODO: start the asynchronous work. Call controller.setDone(state)
        // when it is finished; postExecute() receives that state.
        controller.setDone(null);
    } catch (Exception e) {
        throw new ActivityFault(activityContext,
                e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
    }
}

@Override
public N postExecute(final Serializable jobId, final ProcessContext<N> processContext)
        throws ActivityFault {
    // TODO: return the result stored for jobId
    return null;
}
```

In plain words:

- `execute(...)` — "the process called me; start the work." When the work
  is finished, call `controller.setDone(state)` exactly once. `state` is
  whatever you want `postExecute` to receive later (often just the jobId).
  The shipped stub calls `setDone(null)` immediately.
- `postExecute(jobId, ...)` — "BW is resuming the process; build the
  output now." It runs on a BW thread after completion and returns the
  activity output. The shipped stub returns `null`, so as shipped this
  activity produces no `jobId`/`result` — it demonstrates the wiring, not
  a working result. Do not judge the palette by a demo run of the stub.
- `cancel(...)` — BW calls this when the job is cancelled. Stop whatever
  you started (threads, calls) here.
- `activityConfig` — the `@Property`-injected model object behind the
  General/Advanced tabs (`getPollIntervalMs()`, `getTimeoutSec()`).

### The typed shape (what new code should use)

PaletteKit also generates a typed base class, and a new palette gets a
typed stub that extends it. To adopt it here: delete
`logic/SubmitJobAsynchronousActivity.java` and re-run `generate` — PaletteKit
creates a fresh typed stub that is never overwritten again. In the typed
shape your class implements one method, `start(input, job)`, and the
generated base owns `execute`/`postExecute`/`cancel`:

- `job.complete(output)` — store the typed output and signal BW
  (`controller.setDone(jobId)`). Completing is the job's one exit; call it
  exactly once.
- `job.fail(exception)` / `job.fail(code, message)` — store a failure;
  `postExecute` then raises it as an activity fault. Throwing from
  `start` is the same thing. To send fault data, throw a
  `SubmitJobFaultException` built from a `SubmitJobFault` bean.
- `job.setPending(timeoutMs)` — call this before `start` returns when the
  work will finish later on another thread. Afterwards `complete`/`fail`
  signal through BW's completion notifier, so they are safe to call from
  the finishing thread. If `start` returns having neither completed nor
  parked the job, the job is failed rather than left hanging.
- `processContext()` — inside `start(...)`, returns the current job's
  `ProcessContext` (job/process instance IDs, resources). It does **not**
  propagate to other threads: after `setPending`, it is `null` on the
  thread that later completes the job, so capture what you need first.

A complete, minimal typed implementation for this example's use case
(verified: this exact class body was compiled and built in a temp copy of
the example):

```java
public class SubmitJobAsynchronousActivity<N> extends SubmitJobActivityBase<N> {

    @Property
    public SubmitJob activityConfig;

    @Override
    protected void start(final SubmitJobInput input, final SubmitJobJob job) throws Exception {
        if (input.getJobPayload() == null || input.getJobPayload().isBlank()) {
            throw new IllegalArgumentException("jobPayload must not be empty");
        }
        final long timeoutMs = activityConfig == null || activityConfig.getTimeoutSec() == null
                ? 60000L : Long.parseLong(activityConfig.getTimeoutSec()) * 1000L;
        final SubmitJobOutput output = new SubmitJobOutput();
        output.setJobId("job-1");
        output.setResult("accepted: " + input.getJobPayload() + " (timeout " + timeoutMs + " ms)");
        job.complete(output);
    }
}
```

Read it as: validate the payload (throwing becomes a fault), read the
**Timeout (s)** Advanced property, fill both required output fields, and
complete the job once. A real implementation would submit the payload to
the external system here and then either complete with the returned
handle, or park and poll:

```java
// pattern sketch — work finishes after start() returns:
job.setPending(timeoutMs);                 // park the process first
new Thread(() -> {                          // poll the external system
    // ... wait pollIntervalMs between checks ...
    job.complete(output);                   // safe from this thread
}).start();
```

That sketch is the shape to copy; the polling loop itself is your product
logic. In the raw-API shape the same idea is `controller.setPending(...)`
plus `AsyncActivityCompletionNotifier.setReady(jobId)` from the finishing
thread — the typed `setPending`/`complete` pair hides exactly that.

## Step 5 - Build

`build` runs `generate`, then compiles everything against your BW
installation, jars the bundles, publishes a p2 repository and assembles the
installable palette under `build/dist/`. `--no-install` stops before
anything is copied into BW or Studio:

```bash
./bin/palettekit build -d examples/async-activity/palette.yaml -o examples/async-activity/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar timestamps differ per build):

```console
[palettekit] rendering Async Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.asynctools.palette.asynctools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.asynctools.palette.asynctools.model (cached c32e4f6d23bbefab)
[palettekit] javac com.acme.bw.asynctools.palette.asynctools.model (11 files)
[palettekit] javac com.acme.bw.asynctools.palette.asynctools.design (6 files)
[palettekit] javac com.acme.bw.asynctools.palette.asynctools.runtime (16 files)
[palettekit] jar com.acme.bw.asynctools.palette.asynctools.design_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.asynctools.palette.asynctools.help_1.0.0.<timestamp>.jar
[palettekit] jar com.acme.bw.asynctools.palette.asynctools.model_1.0.0.<timestamp>.jar
[palettekit] jar com.asme.bw.asynctools.palette.asynctools.runtime_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.asynctools.palette.asynctools.design.feature
[palettekit] feature com.acme.bw.asynctools.palette.asynctools.model.feature
[palettekit] feature com.acme.bw.asynctools.palette.asynctools.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [2 seconds].
[palettekit] wrote 8 documentation file(s) to <workdir>/build/dist/palette/1.0.0/doc
[palettekit] demo archive <workdir>/build/dist/AsyncTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

What the build checks: the rendered workspace is internally consistent
("workspace verification"), the model is EMF-generated and compiled, every
Java file — including yours in `logic/` — compiles against BW's JDK
("javac" per bundle; note the runtime bundle has 16 files here because the
typed base, job handle and fault classes are generated alongside your
class), and the assembled palette passes verification before it is written
to `build/dist/palette/1.0.0/`. `build` also writes
`build/dist/AsyncTools-1.0.0.zip`, the shareable package. A `Note:` line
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
./bin/palettekit install -d examples/async-activity/palette.yaml -o examples/async-activity/build --bw-home "$BW_HOME"
```

A successful install copies the palette into
`$BW_HOME/bw/palettes/asynctools/1.0.0/`, writes the link file BW reads at
startup, p2-installs the design bundles into Studio and refreshes the
launch configuration. **Restart Business Studio afterwards.** To verify
the palette landed, expand the **Async Tools** drawer in the palette view
of a process and look for `SubmitJob` (Step 7). For the full checklist when
the drawer does not appear, see
[FAQ — Palette not visible in Studio after install](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install).

Finish Step 4 before you judge a run: with the shipped stub logic the
activity returns no output, so a first Studio run of the unedited example
shows the wiring but no `jobId`/`result`.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Not verified by the author of this guide"
    The Studio clicks below follow the
    [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio)
    and the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio).
    The author verified validate/plan/generate/build only; the Studio
    steps were not clicked through for this guide.

1. Create (or open) a BW application and a process in Studio.
2. In the palette view, expand the **Async Tools** drawer. `SubmitJob` is
   listed there.
3. Drag `SubmitJob` into the process **between** two activities — for
   example a Timer starter before it and a Log activity after it. Unlike a
   starter it has an Input tab and cannot start a process by itself.
4. Set the properties: **Poll Interval (ms)** on the General tab (default
   `1000`); **Timeout (s)** on the Advanced tab (default `60`).
5. On the Input tab, map a string to `jobPayload` (for example map the
   Timer's output, or a literal on the Timer side of the mapping).
6. Map the Output fields (`jobId`, `result`) into the following activity,
   for example into a Log activity's message, so you can read the result.
7. Run the application: right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
8. With the typed logic from Step 4, the following activity receives
   `jobId` = `job-1` and `result` = `accepted: <your payload> (timeout
   60000 ms)`. The process was parked between submit and complete; with
   the `setPending` pattern it stays parked until the polling thread
   completes the job.

Known gotcha: after installing a new palette, a run can report a missing
bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`).
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again so Studio creates a fresh one against the
new palette.

## Step 8 - Generate and run a demo application (optional)

This descriptor declares no `demo.appDir`, but you can let PaletteKit
create a demo application with BW's headless designer. An async activity
is not a starter, so the generated process starts with a **Timer**, then
`SubmitJob`. The palette must already be installed (Step 6) so the
designer can resolve the activity type.

!!! warning "Not run by the author of this guide"
    `test --generate-demo` drives BW's headless designer and was not run
    while writing this page. Mechanics below follow
    [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

```bash
./bin/palettekit test -d examples/async-activity/palette.yaml -o examples/async-activity/build --bw-home "$BW_HOME" --generate-demo
```

The generated application (a BW module plus an `.application` project)
lands in `examples/async-activity/build/demo-bwapp/` by default, with
sample property values and a simple input mapping written into the
process. Import both projects into Studio (*File > Import > General >
Existing Projects into Workspace*), open the process, and run the
`.application` project as in Step 7. Expect the Timer to start the
process and `SubmitJob` to run next; a real `jobId`/`result` appears only
with working logic from Step 4 — the shipped stub returns no output. No
`.bwt` test is created by `--generate-demo`.

## Try it yourself

1. **Fail with an empty payload.** With the typed logic, map an empty
   string to `jobPayload` and run. Expect: the activity faults with
   `jobPayload must not be empty`, visible in the process error branch —
   throwing from `start` is the same as `job.fail(...)`.
2. **Park the job.** Replace the immediate `job.complete(output)` with
   `job.setPending(timeoutMs)` and complete from a thread that sleeps a
   few seconds first. Expect: the process stays parked for those seconds
   (no engine thread is held), then resumes with your output. Remember
   `processContext()` is `null` on the completing thread.
3. **Add a property.** Add a `priority` enum property on the General tab.
   Expect: it appears in Studio after rebuild/reinstall, and
   `activityConfig.getPriority()` is available in `start(...)`.
4. **Send fault data.** Throw a `SubmitJobFaultException` carrying a
   `SubmitJobFault` with `errorCode` set. Expect: the process error branch
   reads `$_error_SubmitJob//errorCode` with your value.
5. **Change the timeout default.** Set the `timeoutSec` default from `60`
   to `5` in `palette.yaml`, rebuild and reinstall. Expect: the Advanced
   tab shows `5`, fresh activity instances use it, and nothing else
   changes.

After each change: `validate`, `generate`, `build --no-install`, verify,
then install and restart Studio before you judge the result in the GUI.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `VALID` never prints; a parser error instead | A YAML mistake in `palette.yaml` (indentation, unknown key) | Read the error line, fix the descriptor, re-run `validate`. The designer (`palettekit ui`) refuses to save an invalid descriptor and shows the same error. |
| Build stops with a BW/JDK error | `BW_HOME` is unset or points at the wrong folder | Set `BW_HOME` as in *Before you start* and pass `--bw-home "$BW_HOME"`. `validate`/`plan`/`generate` work without BW; `build` does not. |
| The **Async Tools** drawer is missing in Studio | Studio was open during install, was not restarted, or the Studio p2 step did not run | Close Studio, re-run plain `install` (not `--no-studio`), restart Studio, then check with `palettekit doctor --bw-home "$BW_HOME"`. Full list: [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install). |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | The saved BWApplication run configuration predates this palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again to create a fresh one. |
| The following activity gets no `jobId`/`result` | The shipped stub logic is still installed: `execute` calls `setDone(null)` and `postExecute` returns `null` | Put real logic in `start(...)` (Step 4 — delete the file and regenerate for the typed stub, or fill in the raw methods), rebuild, reinstall, restart Studio. |
| The process hangs at `SubmitJob` forever | The job was neither completed nor parked | In the typed shape, `start` must end with exactly one of `job.complete(...)`, `job.fail(...)`, or `job.setPending(...)` followed by a later complete/fail. Returning without any of them fails the job with an explanatory message instead of hanging — if you see that fault, one exit on every path is missing. |
| The activity faults with a required-output message | A required output field (`jobId`/`result`) was left unset when completing | Set both fields on the output bean before `job.complete(output)` on every path. |
| `processContext()` is `null` in my completing thread | Expected: the context is a `ThreadLocal` set around `start(...)` only | Capture job/process IDs inside `start(...)` before `setPending(...)`; do not carry the context to other threads. |

## Next steps

- [Signal-In Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/signalin-activity/) —
  the third shape: a process that already started, pauses, and waits for a
  signal matched by correlation.
- [Starter Only](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/starter-only/) —
  if you skipped it: the activity that starts processes instead of
  sitting inside one.
- [SDK Palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sdk-palette/) —
  starter, sync and async activities together in one palette.
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/) —
  the boundary between your code and generated code, for every kind.
