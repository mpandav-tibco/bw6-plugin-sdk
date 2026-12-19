# PaletteKit JUnit 5 extension

Runtime tests for BW applications backed by the headless `palettekit engine`.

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

`@BWEngineTest` is a class/method annotation. For each test class the
extension:

1. **starts** `palettekit engine ... --keep` as a background process in
   `@BeforeAll` and waits for `Started BW Application` in `engine.log`;
2. lets the test body run a `.bwt` suite through `/bwut/tests/runtest` with
   `BWEngineExtension.runSuite(suite, reportOut)`;
3. **stops** the engine in `@AfterAll`: SIGINT on macOS/Linux (the CLI then shuts
   down the BW JVM); on Windows the launcher and every process it started are
   ended, because ending only the launcher would leave the BW JVM running. Anything
   still alive after 15 s is force-killed.

A test can also check what the application did by reading the engine log
(`BWEngineExtension.engineLog()`), for example a line written by the Log activity.

## Configuration

Annotation attributes are optional; empty values fall back to system
properties so one compiled test can run on any machine:

| Attribute | System property | Meaning |
|---|---|---|
| `bwHome` | `bw.home` | BW installation home, the folder containing `bw/`, `studio/` and `tibcojre64/` (required by the engine) |
| `workspace` | `bw.workspace` | Studio workspace with a BW Application launch config (enables `--studio-launch`) |
| `apps` | `bw.apps` | Comma-separated BW module and `.application` project directories |
| `suite` | `bw.suite` | Default suite (the example test reads it directly) |
| `reportOut` | `bw.report` | Default report file |
| `palettekit` | `palettekit.bin` | PaletteKit launcher (default `palettekit` on PATH). On Windows use `bin\palettekit.cmd` |
| `port` | `bw.port` | Engine HTTP port (default 8090). The extension sets `bw.port` itself, so `runSuite` uses the same port |
| `timeout` | - | Seconds to wait for the application (default 300) |
| `testMode` | - | Start the engine with `--test-mode`. Needed for `runSuite`; process starters such as timers do not fire in this mode (default `false`) |
| `engineArgs` | `bw.engine.args` | Extra `palettekit engine` arguments, e.g. `--custom-args-file args.txt` (the property is whitespace separated) |
| - | `palettekit.python` | Interpreter used to run a launcher that is not a `.exe`, `.cmd` or `.bat` on Windows (default `python`) |

On Windows the interpreter must have PyYAML. `bin\palettekit.cmd` reads
`PALETTEKIT_PYTHON` for that.

## Build and run

```bash
BW_HOME=/path/to/tibco/bw6/6.13 ./build.sh   # macOS, Linux, or Git Bash on Windows
```

`build.sh` finds the JUnit 5 jars and `javac` in the BW installation, so no
network access is needed, and prints the exact `java` commands for your platform
(`;` between classpath entries on Windows). `RunTests` is a tiny JUnit Platform
launcher because BW does not ship the console-standalone jar:

```bash
# unit tests of the extension itself (no engine)
java -cp "<jars>:out:out-test" com.acme.palettekit.junit.RunTests \
  com.acme.palettekit.junit.BWEngineExtensionTest

# an engine test
java -cp "<jars>:out:out-test" -Dpalettekit.bin=<repo>/bin/palettekit \
  -Dbw.home=<BW_HOME> -Dbw.apps=<module>,<application> \
  com.acme.palettekit.junit.RunTests <test class>
```
