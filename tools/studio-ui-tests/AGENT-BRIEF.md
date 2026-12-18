# Studio UI validation — agent brief

Read this before touching anything. You own exactly one row of `QUEUE.md`.

## Ground rules

- Repo: `/Users/milindpandav/git/tibco-platform/palettekit` (git, branch `docs/concise-user-docs`, lots of uncommitted work).
- **Never** commit, push, publish, deploy docs, or revert other people's changes.
- Do not edit `docs/` — documentation is updated by the orchestrator after tests pass.
- Only one Studio instance may run. `run.sh` and `with-lock.sh` share a lock; never delete the lock directory by hand while a run is active.
- Do not leave Studio processes running: `run.sh` always exits by itself (watchdog). If you must kill one, `pkill -f TIBCOBusinessStudio`.

## Full-screen rule

`AbstractUiTest.setUp()` expands the Studio workbench window to the whole
primary monitor client area before any test runs (prints
`[ui-test] workbench window expanded to <bounds>`). Do not shrink or move the
window. During exploration, expand hidden views/sections and dump controls from
the full-screen layout so no option is clipped or scrolled out of view; report
anything that is only reachable in the expanded layout.

## Tools

```
tools/studio-ui-tests/build.sh                 # compile + deploy the test bundle (after any Java change)
tools/studio-ui-tests/run.sh <TestClass> <WorkspaceTemplate> [ConfigFile]
tools/studio-ui-tests/with-lock.sh <cmd...>    # any palette build/install command
```

`run.sh` copies the workspace template to a temp dir, launches Studio headless with
`-clean`, runs the JUnit class, prints PASS/FAIL per test, writes a JUnit XML report
and exits non-zero on failure. Read the printed failure text first; the Studio log
path is printed too.

## Test classes

- `ShowcaseClientUiTest` — shared-resource editor of ui-showcase (PASS).
- `RunShowcaseUiTest` — activity editor of ui-showcase (PASS). Read it: it is the
  reference for selecting an activity and reading its property page.
- `PropertyRulesUiTest` — property-rules conditional rules (currently failing).
- `ExampleUiTest` — generic: reads `.ui-test/activities.txt` from the workspace,
  selects each activity in the outline and asserts every declared General-tab
  property label is rendered.
- `ActivityEditorUiTest` — base class with navigation/widget helpers.

`configs/<example>.txt` holds `Activity<TAB>Label<TAB>Label...` per line, generated
from each descriptor. To put it in the workspace, copy it to
`<workspace>/.ui-test/activities.txt` in the template before running.

## Environment

- `BW_HOME=/Users/milindpandav/tibco_home/bw6/6.12`; launcher
  `$BW_HOME/studio/4.0/MacOS/TIBCOBusinessStudio`.
- Palettes already installed: ui-showcase, property-rules, custom-tab, demo-tools,
  inheritance, multi-sr-demo, graphql-connector, sdk-palette, ...
- The old hand-built `examples/sharedresource-apiconnection` bundles (not a
  PaletteKit palette; installed 2026-12-12) were disabled because they register
  the same `apiconnectionResource` extension parser as the inheritance example
  and fail to load (`JndiResourceFactoryImpl`). Their jars are backed up in
  `$BW_HOME/.stale-apiconnection-backup/`. Do not re-enable them.
- Build/install an example palette:
  ```
  ./bin/palettekit build -d examples/<name>/palette.yaml -o examples/<name>/build --bw-home $HOME/tibco_home/bw6/6.12 --no-install
  ./bin/palettekit uninstall -d examples/<name>/palette.yaml -o examples/<name>/build --bw-home $HOME/tibco_home/bw6/6.12
  ./bin/palettekit install -d examples/<name>/palette.yaml -o examples/<name>/build --bw-home $HOME/tibco_home/bw6/6.12
  ```
  Wrap all three in `with-lock.sh` (or run them as one locked shell). p2 warnings are benign.
- Demo workspace: `./bin/palettekit test -d examples/<name>/palette.yaml -o examples/<name>/build --bw-home $HOME/tibco_home/bw6/6.12 --generate-demo`
  produces `examples/<name>/build/bwdesign-workspace`. `--dry-run` prints the
  headless script without launching.

## Pitfalls that cost hours

1. **Every SWT widget read must run on the UI thread** (`Display.syncExec`). Use the
   `inUi(...)` helper in `ActivityEditorUiTest`. Off-thread reads return empty text or
   `***WARNING: SWT.WrongThread***`.
2. The SWTBot bot must be constructed on the UI thread — use `AbstractUiTest.bot()`.
3. Call `view.show()` on the Properties/Outline view before reading its widgets;
   a hidden view has stale or missing widgets.
4. Tree item texts carry decorations and lazy children — match by prefix and retry.
5. Studio keeps non-daemon threads after the workbench closes; the watchdog in
   `AbstractUiTest` calls `Runtime.halt(0)`. Do not remove it.
6. Screenshots work on this Mac: `screencapture -x /tmp/shot.png` writes a PNG
   of the screen (including any running Studio window), and you can view it by
   reading the PNG. `run.sh` also captures one every ~15s into
   `<report dir>/shots/` and prints the path. Use them to see the whole screen
   and every visible option during exploration/failure diagnosis.
7. If a test needs a widget dump, print labels/tree texts from inside `syncExec` and
   read them from the run output.

## Definition of done for your case

1. Palette builds and installs.
2. Demo workspace exists.
3. Your Studio UI test passes with **no manual interaction**, and asserts real
   controls (labels, editors, tables, buttons, enablement), not just "editor opened".
4. If a real generator bug surfaces, fix it in `palettekit/` (not in the example),
   rebuild/reinstall the palette, regenerate goldens
   (`UPDATE_GOLDEN=1 python3 -m unittest tests.test_snapshots`, review the diff),
   and re-run green.
5. Set your row in `QUEUE.md` to `pass` (or `blocked` + one-line reason).
6. Report: root cause of any failure, files changed, the exact final `run.sh` command
   and its PASS/FAIL summary.
