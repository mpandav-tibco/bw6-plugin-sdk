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

![The Studio Palette drawer: installed palettes, one expanded to its activities](assets/palette-drawer.png)

*Step 2's check: the palette drawer after install - installed palettes at a glance, one expanded to its activities.*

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

The full option list is `palettekit test --help`. The defaults worth knowing:
`--port` 8090, `--timeout` 300 s; without `--bw-home` the command prints the
Maven/Studio instructions instead of running.

### Generate the demo application with bwdesign

When BW is installed but no demo application exists yet, `--generate-demo`
creates it with BW's own headless designer console:

```bash
palettekit test -d palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

- Writes to `<out>/demo-bwapp` by default; the descriptor's `demo.appDir` is a
  read location unless you pass `--demo-dir`, and an existing target is refused
  unless `--force`. A failed or partial run leaves an existing demo application
  untouched.
- Sample values come from the descriptor default, otherwise per control: a
  plausible path for file/directory properties, ISO-8601 for `datetime`, the
  first enum value for combos, the Timer activity name for `activityReference`.
  Complex/repeating input fields and table properties are skipped.
- The palette must already be installed in Studio so `bwdesign` can resolve the
  activity type. `--dry-run` prints the console script without starting BW.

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

The full option list is `palettekit engine --help`. Exit codes: `0` started
(and tests passed), `1` application did not start, `2` configuration error or
test execution failed, `130` interrupted with Ctrl+C.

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
on any machine (`bw.home`, `bw.workspace`, `bw.apps`, `bw.suite`, `bw.report`,
`palettekit.bin`, `bw.port`) - see the extension's README for the mapping.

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

The real-Studio UI test harnesses live in
[`tools/qa-studio-ui-windows/`](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/tools/qa-studio-ui-windows)
and [`tools/qa-studio-ui-macos/`](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/tools/qa-studio-ui-macos)
(the macOS one also produces the docs screenshots). They are QA tooling, not
part of the user workflow.