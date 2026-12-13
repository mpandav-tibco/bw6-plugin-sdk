# PaletteKit JUnit 5 extension

Design-time tests for BW projects, backed by the same headless `bwdesign`
console PaletteKit uses.

```java
@BWDesignTest(projects = "examples/demo-tools/bwapp")
class PriceOrderDesignTest {
    @Test
    void projectIsValid() {
        // validation happens in the extension; the test body is optional
    }
}
```

`BWDesignExtension` imports the projects into a temporary workspace, runs
`system:validate` (or the modules you list), fails on any `[ERROR]`, and deletes
the workspace afterwards.

### Runtime test

`@BWEngineTest` starts the real headless engine through `palettekit engine`:

```java
@BWEngineTest(
    bwHome = "/opt/tibco/bw6/6.12",
    workspace = "/path/to/studio-workspace",
    apps = { "/path/to/GraphQLDemo", "/path/to/GraphQLDemo.application" },
    suite = "Tests/MyTestSuite.xml",
    reportOut = "target/bw-report.xml")
class GraphQLQueryTest {
    @Test
    void activityRuns() {
        // the engine (and the suite) already ran; assert on the report if needed
    }
}
```

Configuration:

| Attribute | Meaning |
|---|---|
| `projects` | folder with flat BW projects (required) |
| `bwHome` | BW home, defaults to `$BW_HOME` |
| `modules` | optional comma-separated modules; defaults to all |

## Build

```bash
./build.sh
```

The script locates the JUnit 5 jars and `javac` in your BW installation, so no
network access is needed.
