# Async Activity

**Motive:** an asynchronous activity. `SubmitJob` returns immediately and the
process resumes later through the BW async callback, so the runtime class is an
`AsyncActivity` (not `SyncActivity`) and the process shows the async invocation
shape.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/async-activity/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/async-activity/palette.yaml -o /tmp/async-activity
./bin/palettekit build    -d examples/async-activity/palette.yaml -o /tmp/async-activity \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/async-activity/palette.yaml -o /tmp/async-activity \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application and expand the **Async Tools** drawer
in a process.

## 5. What to see and try

Drop `SubmitJob` between two activities. Its General tab has
`Poll Interval (ms)`, Advanced has `Timeout (s)`, and the Input/Output tabs show
`jobPayload` in and `jobId`/`result` out plus a fault. In the process, the
activity is an async activity - the process waits for the callback rather than
blocking the engine thread. Change the timeout property and inspect the saved
process configuration.

## 6. Look for in the generated workspace

- `logic/SubmitJobAsynchronousActivity.java` (`extends AsyncActivity`), created once next to `palette.yaml` and never overwritten
- `...runtime/OSGI-INF/submitjob.xml` SCR component
- `...design/SubmitJobGeneralSection.java` and input/output editor sections
- `...design/schema/SubmitJobSchema.xsd` with `SubmitJobInput`,
  `SubmitJobOutput` and `SubmitJobFault`
