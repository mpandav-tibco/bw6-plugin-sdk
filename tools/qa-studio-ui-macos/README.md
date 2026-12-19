# QA: Studio UI sweep harness (macOS)

SWTBot tests that drive a real TIBCO Business Studio 6.12 session on **macOS** to
validate every example palette (property controls, rules, tabs, shared-resource
editors, schema pickers, starter/async/signal-in pages). This is QA tooling for
**manual validation**, not CI and not part of the user workflow. The Windows
suite lives in `tools/qa-studio-ui-windows/`.

- Requires `BW_HOME` (a BW 6.12 install with Studio), the example palettes
  installed, and an interactive desktop. `build.sh` deploys the test bundle into
  Studio's plugins directory, so use a scratch install.
- Results and gaps: `QUEUE.md` (case status), `COVERAGE.md` (UI-item evidence),
  `FINDINGS.md` (known limitations).
- Last full sweep: all queued cases passed on macOS, BW 6.12.

The harness launches Studio headless (`-clean`), runs a JUnit 3 SWTBot test,
writes a JUnit XML report, captures periodic screenshots into the report
`shots/` directory, and exits automatically.

## Build and run

Build and deploy the harness jar into the local Studio install:

```bash
tools/qa-studio-ui-macos/build.sh
```

Run one case (the workspace is copied to a temp dir). The first argument is any
test class from `src/`; the optional config file lists
`Activity<TAB>Label[, Label...]` rows for the generic label sweep:

```bash
tools/qa-studio-ui-macos/run.sh com.acme.bw.uishowcase.uitest.ExampleUiTest \
  examples/sdk-palette/build/bwdesign-workspace \
  tools/qa-studio-ui-macos/configs/sdk-palette.txt
```

`run.sh` and `build.sh` take a shared lock (`$TMPDIR/studio-ui-tests.lock`) so
only one Studio instance runs at a time. To run the whole sweep serially, use
`tools/qa-studio-ui-macos/run-all.sh` (it runs every case in `QUEUE.md` order and
needs the palettes installed and demo workspaces generated). Run only against
a local BW/Studio install.

![The Studio UI test harness running in a headless Studio session](../../docs/assets/ui-studio-test-harness.png)

*The full-screen Studio workbench during a harness run.*

## Agent runbook

Read this before touching anything. You own exactly one row of `QUEUE.md`.

**Ground rules**

- Repo: the PaletteKit checkout.
- **Never** commit, push, publish, deploy docs, or revert other people's changes.
- Do not edit `docs/` - documentation is updated by the orchestrator after tests pass.
- Only one Studio instance may run. `run.sh` and `with-lock.sh` share a lock; never delete the lock directory by hand while a run is active.
- Do not leave Studio processes running: `run.sh` always exits by itself (watchdog). If you must kill one, `pkill -f TIBCOBusinessStudio`.

**Test sources and configs**

Test classes live in `src/` (24 Java files: `AbstractUiTest` and
`ActivityEditorUiTest` are the base classes with navigation/widget helpers plus
one test per case). `QUEUE.md` maps each case to its Studio test; read the test
source for the class you run. `configs/<example>.txt` holds
`Activity<TAB>Label<TAB>Label...` per line, generated from each descriptor. To put
it in the workspace, copy it to `<workspace>/.ui-test/activities.txt` in the
template before running.

**Full-screen rule**

`AbstractUiTest.setUp()` expands the Studio workbench window to the whole
primary monitor client area before any test runs (prints
`[ui-test] workbench window expanded to <bounds>`). Do not shrink or move the
window. During exploration, expand hidden views/sections and dump controls from
the full-screen layout so no option is clipped or scrolled out of view; report
anything that is only reachable in the expanded layout.

**Pitfalls that cost hours**

1. **Every SWT widget read must run on the UI thread** (`Display.syncExec`). Use the
   `inUi(...)` helper in `ActivityEditorUiTest`. Off-thread reads return empty text or
   `***WARNING: SWT.WrongThread***`.
2. The SWTBot bot must be constructed on the UI thread - use `AbstractUiTest.bot()`.
3. Call `view.show()` on the Properties/Outline view before reading its widgets;
   a hidden view has stale or missing widgets.
4. Tree item texts carry decorations and lazy children - match by prefix and retry.
5. Studio keeps non-daemon threads after the workbench closes; the watchdog in
   `AbstractUiTest` calls `Runtime.halt(0)`. Do not remove it.
6. Screenshots work on this Mac: `screencapture -x /tmp/shot.png` writes a PNG
   you can read back. `run.sh` also captures one every ~15s into
   `<report dir>/shots/`; use them to see the whole screen during diagnosis.
7. If a test needs a widget dump, print labels/tree texts from inside `syncExec` and
   read them from the run output.

**Definition of done for your case**

1. Palette builds and installs.
2. Demo workspace exists.
3. Your Studio UI test passes with **no manual interaction**, and asserts real
   controls (labels, editors, tables, buttons, enablement), not just "editor opened".
4. If a real generator bug surfaces, fix it in `palettekit/` (not in the example),
   rebuild/reinstall, regenerate goldens
   (`UPDATE_GOLDEN=1 python3 -m unittest tests.test_snapshots`, review the diff),
   and re-run green.
5. Set your row in `QUEUE.md` to `pass` (or `blocked` + one-line reason).
6. Report: root cause of any failure, files changed, the exact final `run.sh` command
   and its PASS/FAIL summary.

## Docs screenshots

Every Studio image in the docs comes from a real harness run, never a mockup.
Run a case with `UITEST_CAPTURE=true`; the captured PNGs land in
`$UITEST_SHOTS_DIR` (default `<report>/doc-shots`):

```bash
UITEST_CAPTURE=true tools/qa-studio-ui-macos/run.sh \
  com.acme.bw.uishowcase.uitest.ShowcaseClientUiTest \
  examples/ui-showcase/build/ui-demo-ws
```

`tools/qa-studio-ui-macos/capture-docs.sh [--publish]` executes the
`run|`/`asset|` manifest `docs-captures.txt` serially under the shared lock:
`run|` entries stage every captured PNG into `doc-shots/`, and `--publish`
copies each `asset|` line into `docs/assets/`. The terminal transcripts in
`docs/snippets/` are regenerated by `tools/capture-docs-snippets.sh` and
embedded with `--8<--`.

## Notes from the headless runs

- The embedded Palette drawer cannot be captured headless, so no Palette
  screenshot is published.
- The headless E4 renderer never lays out editor parts, so printing an editor
  widget directly yields a blank sliver; `saveScreenshot` then lays the editor
  form out at a concrete size and prints the real fields. A capture shows the
  editor state at capture time (for example a checkbox the test clicked just
  before).
- Editors whose display name collides with an installed palette (sdk-palette's
  ApiConnection, the sr-packs fixture's HTTP Connection) need the conflicting
  palette uninstalled for the capture run and reinstalled afterwards.
