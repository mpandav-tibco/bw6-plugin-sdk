# PaletteKit JUnit 5 extension

Runtime tests for BW applications backed by the headless `palettekit engine`.

```java
@BWEngineTest
class GraphQLDemoEngineTest {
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
3. **stops** the engine in `@AfterAll` by sending SIGINT (the CLI then shuts
   down the BW JVM), force-killing it if it does not exit within 15 s.

## Configuration

Annotation attributes are optional; empty values fall back to system
properties so one compiled test can run on any machine:

| Attribute | System property | Meaning |
|---|---|---|
| `bwHome` | `bw.home` | TIBCO home (required by the engine) |
| `workspace` | `bw.workspace` | Studio workspace with a BW Application launch config (enables `--studio-launch`) |
| `apps` | `bw.apps` | Comma-separated BW module and `.application` project directories |
| `suite` | `bw.suite` | Default suite (the example test reads it directly) |
| `reportOut` | `bw.report` | Default report file |
| `palettekit` | `palettekit.bin` | PaletteKit executable (default `palettekit` on PATH) |
| `port` | `bw.port` | Engine HTTP port (default 8090) |
| `timeout` | - | Seconds to wait for the application (default 300) |

## Build and run

```bash
./build.sh

java -cp "<junit jars>:out:out-test" \
  -Dpalettekit.bin=<repo>/bin/palettekit \
  -Dbw.home=<TIBCO_HOME> -Dbw.workspace=<studio workspace> \
  -Dbw.apps=<module>,<application> -Dbw.suite=<suite XML> \
  com.acme.palettekit.junit.RunTests
```

`build.sh` locates the JUnit 5 jars and `javac` in the BW installation, so no
network access is needed. `RunTests` is a tiny JUnit Platform launcher because
BW does not ship the console-standalone jar.
