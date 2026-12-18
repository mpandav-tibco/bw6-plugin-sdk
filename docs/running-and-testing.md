# Running and testing

You have a descriptor and a built palette - now run it. This page covers the
pipeline stages, `palettekit test`, the headless engine and the JUnit 5
extension. For every command option see the [CLI reference](CLI.md).

The commands below use the `palettekit` CLI - install it as shown in the
[home page install block](index.md#install) (`pip install git+https://github.com/mpandav-tibco/bw6-plugin-sdk.git`,
or `pip install -e .` from a checkout; `./bin/palettekit` runs without
installing).

## Pipeline stages

Every command works on the same descriptor and writes to the same output
directory (`-o`, default `build`):

```mermaid
flowchart LR
    V["validate<br/>parse + check"] --> P["plan<br/>what will be generated"]
    P --> G["generate<br/>Eclipse projects"]
    G --> B["build<br/>compile + jar + p2 + assemble"]
    B --> I["install<br/>BW6 + Studio"]
    I --> R["run<br/>Studio, engine or test"]
    B --> T["test / engine<br/>headless run"]
```

| Stage | Command | Output | Needs BW |
|---|---|---|---|
| Check | `palettekit validate -d palette.yaml` | nothing (exit code + message) | no |
| Inspect | `palettekit plan -d palette.yaml` | human-readable plan (`--json` available) | no |
| Render | `palettekit generate -d palette.yaml -o build` | `build/workspace/` Eclipse projects | no |
| Package | `palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"` | `build/dist/` palette, p2 repo, demo zip | yes - `--bw-home` supplies the bundled JDK and p2 tooling |
| Publish | `palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"` | palette in `$BW_HOME`, Studio p2 profile | yes |
| Verify | `palettekit test ...` / `palettekit engine ...` | engine log and test report | yes |
| Iterate | `palettekit dev -d palette.yaml -o build --bw-home "$BW_HOME"` | rebuild + reinstall on change | yes |

Useful flags: `build --no-install` stops after assembling `build/dist/`;
`install --no-studio` stops before the Studio p2 step; `dev --once` runs a
single rebuild/reinstall cycle instead of watching.

Where the artifacts land:

```
build/workspace/                 generated Eclipse projects
build/dist/palette/<version>/    installable palette (design, runtime, p2 repo)
build/dist/demo/studio-projects/ the generated palette projects (design, model, runtime)
build/dist/demo/bw-app/          the sample BW application (only if the descriptor sets demo.appDir)
build/dist/<Name>-<version>.zip shareable package (palette/ + demo/)
```

## Run the demo application in Studio

The most direct way to see your activity run is in Business Studio. Install the
palette first (`palettekit install`, then restart Studio), then:

1. **Import the BW application.** From the built zip (or `build/dist/demo/bw-app/`)
   import the two application projects, for example `PriceOrderDemo` and
   `PriceOrderDemo.application` (*File > Import > General > Existing Projects
   into Workspace*). A palette without `demo.appDir` has no `bw-app/`; create
   your own application and process instead, as in the
   [tutorial](tutorial.md#5-see-it-in-studio).
2. Open the process (for the demo, `Processes/.../MainProcess.bwp`) and check the
   activity is in the **<Palette name>** drawer.
3. Right-click the **`.application`** project and choose **Run As > BW
   Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.

!!! note "Windows"
    The CLI pipeline and the headless engine both run on Windows 11; see the
    [support matrix](support-matrix.md#platforms) for the BW versions verified
    there. Run the demo from Studio if the engine cannot start.

## `palettekit test`

`test` runs the descriptor's demo application through the engine. It reads
`demo.appDir` from the descriptor, finds the BW module and `.application`
project, turns the module's `Tests/*.bwt` files into the suite XML the engine
expects, and either runs it or prints Maven/Studio instructions.

!!! warning "BW 6.13"
    `.bwt` suites do not run on BW 6.13 today: the `/bwut` service needs test
    mode (`--test-mode`, implied by `--suite-xml`), which also stops process
    starters from firing, and with test mode on the BW 6.13 runner answers
    `this.system is null` and no suite runs. Use `test --unit` for logic
    tests, or run the demo application in Studio.

```bash
palettekit test -d palette.yaml -o build --bw-home "$BW_HOME" \
  --workspace /path/to/studio-workspace
```

| Option | Meaning |
|---|---|
| `-d, --descriptor` | the palette descriptor |
| `-o, --out` | where the suite XML and report are written |
| `--bw-home` / `BW_HOME` | TIBCO home; without it, instructions are printed instead of running |
| `-w, --workspace` | Studio workspace with a BW Application launch configuration |
| `--port` | engine HTTP port (default 8090) |
| `--timeout` | seconds to wait for the application (default 300) |
| `--suite-xml` | use this suite instead of generating one from `.bwt` files |
| `--report-out` | write the engine test report here |
| `--dry-run` | prepare the suite and print the command without starting the engine |
| `--generate-demo` | create the demo BW application with `bwdesign` before testing |
| `--demo-dir` | demo application directory: read from here, or with `--generate-demo` write the generated projects here (default: `demo.appDir` when testing, `<out>/demo-bwapp` when generating) |
| `--force` | with `--generate-demo`, replace an existing demo application directory |
| `--demo-export` | validate and export the generated application as an EAR |
| `--bwdesign-timeout` | seconds to wait for `bwdesign` (default 900) |

### Generate the demo application with bwdesign

When BW is installed but no demo application exists yet, `--generate-demo`
creates it with BW's own headless designer console instead of hand-written
`.bwp` XML:

```bash
palettekit test -d palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

The console script calls `system:createBWApplicationModule`,
`system:createActivity` and `system:linkActivity` in a first session; the
workspace and console log are kept under `<out>/bwdesign-workspace/`. The
headless profile has no `configureActivity` or `createTest*` commands (BW
6.13 reports `Command not found` for them), so PaletteKit writes the sample
property values and simple input mappings into the generated `.bwp` itself
and runs `system:validate` (and optionally `system:export`) in a second
session on the same workspace; no `.bwt` test is created. The activity
metadata comes from the descriptor: the type ID is
`bw.<palette.name>.<activity.name>` (lower-cased), `kind: starter` decides
whether the activity is the process starter (otherwise a Timer starter is
inserted; a `signalin` activity also gets the Timer, because a Signal-In is
not a process starter, and the process is configured for Single AppNode
activation with a Conversation correlation), and `demo.appDir` is not
required.

Generation writes to `<out>/demo-bwapp` by default; the descriptor's
`demo.appDir` is only a read location and is never overwritten unless it is
passed explicitly as `--demo-dir`. Projects are built in a temporary
directory and swapped into place only after a successful run, so a failed or
partial run leaves an existing demo application untouched. An existing
non-empty target is refused unless `--force` is given. Descriptor values with
control characters (newlines, tabs, ...) are rejected instead of being written
into the generated process.

`--dry-run` prints the console script without starting BW. Without
`--generate-demo` (or without a BW installation) `test` keeps its previous
behaviour: it uses `demo.appDir` and prints Maven/Studio instructions when the
headless engine cannot run. The palette must already be installed in Studio so
`bwdesign` can resolve the activity type; complex/repeating input fields and
table properties are skipped (a table holds typed rows, not a scalar sample
value, and no validator requires a row). Sample values come from the
descriptor default when present, otherwise per control: a plausible path for
file/directory properties, ISO-8601 for `datetime`, the first enum value for
combo properties, and the Timer activity name for `activityReference`.

Real output for an example without `.bwt` files:

```console
$ palettekit test -d examples/demo-tools/palette.yaml -o build --dry-run
[palettekit] demo module: <repo>/examples/demo-tools/bwapp/PriceOrderDemo
[palettekit] demo application: <repo>/examples/demo-tools/bwapp/PriceOrderDemo.application
[palettekit] headless engine is not available (no BW installation detected).
The demo test suite was still prepared:
  suite: (no .bwt tests found)

Run it with one of:
  palettekit engine --bw-home <BW_HOME> --workspace <studio-workspace> --studio-launch \
      --app <demo-app-dir>/<Module> --app <demo-app-dir>/<Application> --suite-xml (no .bwt tests found)

  Maven (from the demo application parent project):
    mvn bw:bwtest

  Business Studio: import the demo projects, right-click the .bwt test,
  'Run As > BW Unit Test'.
  descriptor: <repo>/examples/demo-tools/palette.yaml
```

`--dry-run` always prints the instructions, even when BW is installed. A
descriptor without `demo.appDir`, or a demo folder without a module and
`.application` project, exits with code `2` and a message saying what is
missing.

### `palettekit test --unit` (engine-free logic tests)

`--unit` runs generated JUnit 5 tests for your activity logic without
starting a BW engine. This is the fast feedback loop for the code under
`logic/`; the engine-backed `palettekit test` above remains the way to test
the whole process.

```bash
palettekit test --unit -d palette.yaml --bw-home "$BW_HOME" -o build
# [palettekit] created .../logic/test/FetchDataLogicTest.java - this file is yours ...
# [palettekit] building runtime workspace at build/workspace
# ...
# [palettekit] unit tests: 1 passed, 0 failed, 1 aborted/skipped, 2 found
```

- The first run creates `logic/test/<Activity>LogicTest.java` per activity
  (user-owned, created once - see [Testing your logic](ACTIVITY-LOGIC.md#testing-your-logic)
  for what each kind's test does and what needs the engine).
- The workspace under `-o` is built (render + EMF codegen + compile) and
  reused while the descriptor and `logic/` are unchanged, so re-runs only
  recompile the tests. The JUnit 5 jars come from the BW installation
  (`eclipse-platform/.../plugins`), the compiled test classes and the tiny
  Platform Launcher runner land in `<out>/unit-tests/` - no Maven/Gradle.
- Exit `0` means every non-aborted test passed; aborted tests (for example
  the sync exception-propagation test while your logic does not throw for
  the sample input) are reported as skipped. Missing BW/JUnit jars, missing
  tests, or a compile failure exit `1` with an actionable message.

## Running the engine directly

`palettekit engine` starts a real BusinessWorks 6 engine, deploys a BW
application and drives it from the command line - no Studio GUI and no Maven.
It reuses the runtime assembly Studio already resolved, or assembles one from
the BW installation and workspace projects.

```bash
palettekit engine --bw-home "$BW_HOME" \
  --workspace /path/to/studio-workspace --studio-launch \
  --app PriceOrderDemo --app PriceOrderDemo.application \
  --osgi-command "ss com.acme" \
  --suite-xml Tests/MyTestSuite.xml --report-out build/report.xml
```

| Option | Meaning |
|---|---|
| `--bw-home` / `BW_HOME` | TIBCO home containing the BW installation (required) |
| `-w, --workspace` | Studio workspace with the BW projects (and, in Studio mode, the launch configuration) |
| `--app` | BW module or `.application` project directory (repeatable) |
| `--studio-launch` | reuse the launch configuration Studio generated for this workspace |
| `--port` | HTTP/OSGi console port (default 8090) |
| `--timeout` | seconds to wait for the application (default 300) |
| `--osgi-command` | OSGi command to run after startup (repeatable) |
| `--suite-xml` / `--report-out` | suite posted to `/bwut/tests/runtest` and where the report is written |
| `--keep` | leave the engine running |
| `--test-mode` | run in BW test mode (implied by `--suite-xml`); timers and listeners do not fire |
| `--config-dir`, `--custom-args-file`, `--keep-config` | where config/logs go, extra JVM arguments, keep them after exit |

Exit codes: `0` started (and tests passed), `1` application did not start,
`2` configuration error or test execution failed, `130` interrupted with
Ctrl+C.

Notes:

- The first run in a workspace should be a Studio **BW Application** launch, so
  Studio writes the launch configuration and `config.ini`
  (`.com.tibco.bw.rad/BWApplication.launch` and
  `.metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini`). Without
  `--studio-launch` the engine assembles its own configuration.
- The engine log is written under the config directory (a temp dir by default);
  pass `--config-dir` or `--keep-config` to keep it.
- Cold start is in the same order of magnitude as Studio's own launch (tens of
  seconds), and port 8090 must be free - pass another `--port` if Studio or a
  mock server is using it.

If the engine cannot start, see [Engine problems](faq.md#engine-does-not-start).

## JUnit 5 extension

`extensions/junit5` wraps the engine for JUnit 5 so a CI job can start BW, run a
`.bwt` suite and shut it down. Annotate a test class with `@BWEngineTest`:

```java
@BWEngineTest
class DemoAppEngineTest {
    @Test
    void suiteRuns() throws Exception {
        String xml = BWEngineExtension.runSuite(Path.of("Tests/MyTestSuite.xml"),
                                                Path.of("target/bw-report.xml"));
        assertTrue(xml.contains("testSuiteResultDTO"));
    }
}
```

For each test class the extension starts `palettekit engine ... --keep` in
`@BeforeAll`, lets the test body post a suite through `/bwut/tests/runtest` with
`BWEngineExtension.runSuite(suite, reportOut)`, and stops the engine in
`@AfterAll` (SIGINT, force-kill after 15 s).

Annotation attributes fall back to system properties so one compiled test works
on any machine:

| Attribute | System property | Meaning |
|---|---|---|
| `bwHome` | `bw.home` | TIBCO home (required) |
| `workspace` | `bw.workspace` | Studio workspace (enables `--studio-launch`) |
| `apps` | `bw.apps` | comma-separated module and `.application` directories |
| `suite` | `bw.suite` | default suite XML |
| `reportOut` | `bw.report` | default report file |
| `palettekit` | `palettekit.bin` | PaletteKit executable (default `palettekit` on PATH) |
| `port` | `bw.port` | engine HTTP port (default 8090) |
| `timeout` | - | seconds to wait for the application (default 300) |

Build and run it with:

```bash
cd extensions/junit5
./build.sh
java -cp "<junit jars>:out:out-test" \
  -Dpalettekit.bin=<repo>/bin/palettekit \
  -Dbw.home=<TIBCO_HOME> -Dbw.workspace=<studio workspace> \
  -Dbw.apps=<module>,<application> -Dbw.suite=<suite XML> \
  com.acme.palettekit.junit.RunTests
```

`build.sh` finds the JUnit 5 jars and `javac` in the BW installation, so no
network access is needed. The extension source is in the repository at
[`extensions/junit5`](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/extensions/junit5).

## Studio UI tests (SWTBot)

The real-Studio UI harness lives in `tools/studio-ui-tests/`. It launches TIBCO
Business Studio 6.12 headless (`-clean`), runs a JUnit 3 SWTBot test, writes a
JUnit XML report, captures periodic screenshots into the report `shots/`
directory, and exits automatically.

Build and deploy the harness jar into the local Studio install:

```bash
tools/studio-ui-tests/build.sh
```

Run one case (workspace is copied to a temp dir; the optional config file lists
`Activity<TAB>Label[, Label...]` rows for the generic label sweep):

![The Studio UI test harness running in a headless Studio session](assets/ui-studio-test-harness.png)

*The full-screen Studio workbench during a harness run.*

```bash
tools/studio-ui-tests/run.sh com.acme.bw.uishowcase.uitest.SdkPaletteUiTest \
  examples/sdk-palette/build/bwdesign-workspace

tools/studio-ui-tests/run.sh com.acme.bw.uishowcase.uitest.ExampleUiTest \
  examples/sdk-palette/build/bwdesign-workspace \
  tools/studio-ui-tests/configs/sdk-palette.txt
```

`run.sh` and `build.sh` take a shared lock (`$TMPDIR/studio-ui-tests.lock`) so
only one Studio instance runs at a time. To run the whole sweep serially, use
`tools/studio-ui-tests/run-all.sh` (it runs every case in `QUEUE.md` order and
needs the palettes installed and demo workspaces generated). The case queue and
per-case status are in `tools/studio-ui-tests/QUEUE.md`; findings and known
limitations are in `tools/studio-ui-tests/FINDINGS.md`. Run only against a
local BW/Studio install (`$HOME/tibco_home/bw6/6.12` by default).

### Docs screenshots

Every Studio image in the docs comes from a real harness run, never a mockup.
Run a case with `UITEST_CAPTURE=true`; the captured PNGs land in
`$UITEST_SHOTS_DIR` (default `<report>/doc-shots`):

```bash
UITEST_CAPTURE=true tools/studio-ui-tests/run.sh \
  com.acme.bw.uishowcase.uitest.ShowcaseClientUiTest \
  examples/ui-showcase/build/ui-demo-ws
```

`tools/studio-ui-tests/capture-docs.sh [--publish]` executes the
`run|`/`asset|` manifest `tools/studio-ui-tests/docs-captures.txt` serially under
the shared lock: `run|` entries stage every captured PNG into `doc-shots/`, and
`--publish` copies each `asset|` line into `docs/assets/`. The terminal
transcripts in `docs/snippets/` are regenerated by `tools/capture-docs-snippets.sh`
and embedded with `--8<--`.

Notes from the headless runs:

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
