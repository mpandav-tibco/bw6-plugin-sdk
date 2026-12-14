# Headless engine requirements

What PaletteKit needs from `palettekit engine` / `palettekit dev --run` so a
palette author can run and test a BW application without opening Business Studio.

Priorities: **MUST** (required for v1), **SHOULD** (expected), **MAY** (nice).

## 1. Goal

Give a plugin developer a one-command, local BW runtime:

```bash
palettekit engine --bw-home "$BW_HOME" \
  --app <bw-module> --app <bw-application> \
  --osgi-command "ss com.acme" \
  --suite-xml Tests/MyTestSuite.xml --report-out build/report.xml
```

It must:

- start a real BW engine with the installed palette,
- deploy a BW application,
- report when the application is running,
- allow tests to execute,
- shut down cleanly.

## 1b. Architectural approach

PaletteKit does not ship an engine. It launches TIBCO's BW engine, so the real
work is **runtime assembly and lifecycle**, not code execution.

From scratch, the design should be layered:

```
EngineSource        where the runtime bundle set and VM arguments come from
      |
BundleResolver      dedupe by symbolic name, version + start-level selection
      |
ConfigWriter        config.ini, dev.properties, data area
      |
LaunchSpec          java executable + VM args + launcher + program args
      |
EngineProcess       start, wait for ready, OSGi/HTTP control, stop
      |
TestRunner          .bwt suite -> /bwut -> report
```

### Engine sources

`--studio-launch` is **one source, not a requirement**. The same contract can
be fed from several places:

| Source | Authority | Pros | Cons |
|---|---|---|---|
| Studio launch config | what the developer's Studio resolved | proven on the machine, exact VM args | workspace-bound, can be stale |
| BW AppNode config | what production actually runs | closest to real runtime | tied to a domain/appnode, may hold state |
| Maven project | dependency-resolved target platform | reproducible, CI-friendly | requires Maven + a mavenized project |
| Auto-scan `BW_HOME` | installed bundles | zero setup | version/start-level ambiguity, fragile |

Desired UX: `palettekit engine --app ...` auto-detects the best source, with
`--source studio|appnode|maven|scan` as an override. `--studio-launch` becomes
`--source studio`.

### Minimal runtime strategy

The engine should carry as few bundles as possible. The production AppNode is
the best baseline because it is already a runtime-only set (roughly 170-200
bundles in a typical install), unlike Studio (1600+ bundles) or a full platform
scan.

1. Start from the AppNode bundle set (`domains/<d>/appnodes/<as>/<an>/config`).
2. Prune non-runtime bundles: Eclipse console, UI, IDE, help, update.
3. Add only the palette runtime bundles and the BW application projects.
4. Resolve missing imports iteratively: read `diag <bundle>`, add the smallest
   providing bundle, repeat.
5. Record the final set in the pinned runtime descriptor with a bundle count
   budget.

Success metric: the GraphQL demo starts with a bundle set close to the
AppNode baseline, not the Studio platform.

### Pinned runtime descriptor

For repeatability, `palettekit engine init` SHOULD resolve a source once and
write a descriptor (bundle list, start levels, VM args, ports, BW version).
`palettekit engine run` then uses that descriptor. This removes Studio and
Maven from the steady-state loop and makes CI deterministic.

### EMF bootstrap

The best fix is a complete bundle set, but the registry issue proved that a
bare Equinox runtime does not always populate `EPackage.Registry` the way
Studio does. A small bootstrap bundle is an acceptable compatibility shim if
it is:

- ordered (WSDL first, then BW core packages),
- idempotent,
- logged,
- removable once the bundle set is correct.

## 2. Non-goals

- replacing Business Studio for design/editing
- running a full production Domain/AppSpace/AppNode with persistence
- a TIBCO Enterprise Administrator or Hawk replacement
- remote/cloud deployment
- GUI

## 3. Runtime model

### 3.0 Inputs and assumptions

An implementer can assume:

- TIBCO Home with BW 6.12 and Business Studio 4.x installed
- a Studio workspace where the BW Application launch has run at least once
  (or another engine source, see 1b)
- a palette installed into `<TIBCO_HOME>/bw/<version>/ext/palettes`
- a BW module and `.application` project to run
- Java 17 from the TIBCO JRE

### 3.1 Local Equinox mode

The engine MUST run as a plain Equinox JVM in local mode:

- no Domain database
- no `bwagent`
- no `bwadmin` deployment step
- no persisted AppSpace/AppNode state

The invocation SHOULD be as simple as:

```bash
palettekit engine --bw-home "$BW_HOME" --app <module> --app <application>
```

The runtime source is selected automatically (see 1b). The current
implementation uses the Studio launch configuration because it is fully
resolved on a developer machine:

- `.com.tibco.bw.rad/BWApplication.launch`
- `.metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini`
- `dev.properties`

That is an implementation detail, not part of the user contract.

### 3.2 Application selection

Given `--app <project>` entries, the engine MUST:

- remove existing workspace application bundles from the resolved source,
- add the requested BW module and `.application` projects,
- write matching `dev.properties` entries
  (`@ignoredot@=true`, then `<Bundle-SymbolicName>=<project dir>` per project).

Without `--app`, it MAY run whatever the source already contains.

The application name used for readiness matching is the project name of the
`.application` project (for example `GraphQLDemo.application`).

### 3.3 Palette discovery

The engine MUST include the runtime bundles of installed palettes:

- read `<BW_HOME>/bw/<version>/ext/palettes/*.link`,
- include every bundle under `<palette>/runtime/plugins`,
- de-duplicate by `Bundle-SymbolicName`, first occurrence wins,
- keep the palette's `lib/bwextension.ini` layout untouched.

### 3.4 EMF package registry

BW's BPEL process deserialization requires all generated EMF packages to be
present in `EPackage.Registry`. Studio normally provides this; a bare Equinox
runtime does not.

The engine MUST bootstrap the registry before the BW application deploys:

- run synchronously at start level 1 (a background thread races with BPEL
  deserialization and a failed EMF class init cannot be retried),
- register `org.eclipse.wst.wsdl.WSDLPackage` first,
- then BW core packages (`bwext`, `bwproperty`, `activityconfig`, ...),
- **do not eagerly initialize** `BwbpelPackage`: it depends on the others and
  will be initialized lazily by BW once they are registered,
- log unresolved package URIs instead of silently failing.

The `-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE=com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry`
property is the intended mechanism and MUST be set. It uses an OSGi bundle
thread-local when available and otherwise falls back to a plain singleton
registry; the bootstrap exists to populate that fallback.

### 3.5 Start levels

Bundles MUST follow the BW start-level rules:

- default start level 5,
- `com.tibco.tpcl.javax.osgi.factories` at level 1,
- `com.tibco.bw.thor.runtime.tools` and `org.eclipse.equinox.common` at level 2,
- `com.tibco.neo.eclipse.support.osgi` at level 3,
- framework beginning start level 10,
- application project bundles started.

## 4. CLI surface

### 4.1 `palettekit engine`

| Option | Requirement |
|---|---|
| `--bw-home` / `BW_HOME` | MUST |
| `--workspace <ws>` | MUST |
| `--studio-launch` / `--source studio` | MAY (source override) |
| `--app <dir>` repeatable | SHOULD |
| `--base-config <config.ini>` | MAY |
| `--source auto\|studio\|appnode\|maven\|scan` | SHOULD |
| `--port <n>` | MUST (default 8090) |
| `--timeout <seconds>` | MUST (default 300) |
| `--osgi-command <cmd>` repeatable | SHOULD |
| `--suite-xml <file>` | SHOULD |
| `--report-out <file>` | SHOULD |
| `--keep` | SHOULD |
| `engine init` (pin runtime descriptor) | SHOULD |

Exit codes:

- `0` application started (and tests passed, if a suite was given)
- `1` application did not start
- `2` engine started but test execution failed

### 4.2 `palettekit dev --run`

SHOULD combine the watch loop with the engine:

```
build palette -> install palette -> start engine -> run app
-> on change: stop, rebuild, reinstall, restart
```

### 4.3 `palettekit test`

MAY provide a test-only entry point that starts the engine, runs a suite and
returns the JUnit-style result without keeping the engine alive.

## 5. Control and test APIs

Once ready, the engine MUST expose the BW HTTP endpoints used by the Maven
plugin:

- OSGi console: `GET /bw/framework.json/osgi?command=<cmd>`
- test debug: `GET /bwut/tests/enabledebug`
- test execution: `POST /bwut/tests/runtest` with the TestSuite XML

`--osgi-command` and `--suite-xml` map directly to these.

## 6. Test harness

The engine SHOULD support:

- BW unit test files (`.bwt`) and test suites,
- activity assertions (input/output/fault),
- mocks for starters (`addInput`),
- a machine-readable report (`--report-out`),
- non-zero exit on failure,
- `--fail-if-no-tests` behaviour configurable.

JUnit 5 integration SHOULD execute a suite from a test class:

```java
@BWEngineTest(workspace = "...", suite = "Tests/MyTestSuite.xml")
class MyActivityTest {
    // extension starts/stops the engine once per class
}
```

## 7. Observability

- Stream engine stdout/stderr live, prefixed/unchanged.
- Write the full engine log to a known file (`engine.log`).
- Print the exact launch command at debug level.
- On failure, print the last N lines and the EMF/bootstrap diagnostics.
- Summarize: application name, start time, ready/impaired state, test counts.

## 8. Lifecycle

- Temporary configuration directories MUST be isolated per run.
- The JVM MUST be terminated on timeout, Ctrl+C, test completion or error.
- `--keep` leaves it running and prints the PID and console URL.
- Re-runs MUST not reuse stale OSGi state (fresh `org.eclipse.osgi` storage).
- Concurrent runs MUST use different ports/config dirs.

## 9. Security

- Bind to localhost only.
- Do not persist credentials.
- Respect the existing BW configuration for SSL/keystores.
- Log no passwords.
- Clean temporary dirs unless `--keep-config`.

## 10. Compatibility

- BW 6.8+ (6.12 validated), Business Studio 4.x.
- macOS (aarch64/x86_64), Linux, Windows.
- Discovery of BW/Studio versions MUST not hardcode `6.12`.
- The engine MUST be optional on hosts without BW.

## 11. Performance

- Cold start target: same order as Studio's own launch (tens of seconds).
- Reuse Studio's resolved configuration when possible.
- Watch mode SHOULD restart only after a successful rebuild.
- EMF bootstrap MUST run synchronously before the BW engine bundles start
  (start level 1); it must not race with application deployment.

## 12. Acceptance criteria

A headless engine v1 is accepted when:

1. `palettekit engine --bw-home "$BW_HOME" --app GraphQLDemo --app GraphQLDemo.application`
   prints `Started BW Application [GraphQLDemo...]` (with the source
   auto-detected or explicitly `--source studio`).
2. The GraphQL Query activity executes against the mock endpoint and the
   output contains `status=200`.
3. `--osgi-command "ss com.acme.bw.graphql"` returns the bundle state.
4. A `.bwt` suite runs through `/bwut/tests/runtest` and produces a report.
5. The engine exits within 10 seconds of Ctrl+C or completion.
6. The same command works for a starter activity and an async activity.
7. No Maven and no Business Studio GUI is required at run time.
8. The JUnit 5 extension can start and stop the engine.

## 13. Known risks

- EMF package registry bootstrap ordering (the only current blocker).
- Multiple bundle versions with the same symbolic name from palette/hotfix
  directories.
- Start-level ordering of BW framework bundles.
- Ports 8090/8080 collisions with a running Studio or mock server.
- Workspace launch configs become stale after palette upgrades; the engine
  should detect and report that.

## 14. Current status

| Area | Status |
|---|---|
| CLI, config generation, bundle discovery | done |
| Reuse Studio launch config, app substitution | done |
| OSGi command + `/bwut` control | done |
| EMF package bootstrap | done (singleton + per-bundle registries seeded; module manifest gets WSDL/core-model wiring) |
| End-to-end app start | done: `Started BW Application [GraphQLDemo.application:1.0.0]`, deterministic over 3 runs |
| GraphQL Query against mock endpoint | done: mock server logs `POST /graphql 200`; report shows `Query` activity coverage |
| `.bwt` suite via `/bwut/tests/runtest` | done: `TestSuiteResultDTO` report written |
| `palettekit test` command | done (engine-backed, or prints Maven/Studio instructions) |
| Non-Studio source (`--source workspace`) | done on this install: 538 bundle refs, `Started BW Application` |
| Async activity (GraphQL connector `GraphQLAsyncRequest`) | done: shared resource configured from `.graphqlclientResource`, mock endpoint returns 200, `processFailures=0` |
| JUnit 5 runtime extension | done: `extensions/junit5` (`@BWEngineTest`, starts in `@BeforeAll`, stops in `@AfterAll`, example suite test) |

The engine launch template now includes the Java 17 `--add-opens`/`--add-exports`
flags from the BW launch template. Without them JAXB fails to initialize
(`NoClassDefFoundError: com.sun.xml.bind.v2.runtime.reflect.opt.Injector`) and
`/bwut/tests/runtest` returns HTTP 500.

Async and starter activities are both verified: `les` lists the instantiated
`TimerEventSource`, and a `GraphQLConnDemo` process using the connector's
`GraphQLAsyncRequest` shared-resource activity completes against the mock
endpoint (`POST /graphql 200`, `processFailures=0`). Reaching that required
three generic palette-codegen fixes: runtime manifests now import
`org.osgi.framework`, shared-resource factories build their own
`ResourceDependencyHandler`, and shared-resource model bundles register a
`SharedResourceConfigPropsProviderFactory` so the `.graphqlclientResource`
attributes reach the ConfigurationAdmin configuration.

## 15. Implementation notes for the next engineer

### Bundle resolution rules

- De-duplicate by `Bundle-SymbolicName` (strip `;singleton:=true`).
- Prefer the highest version, except that `system/hotfix` wins over `system`.
- Keep platform fragments (`org.eclipse.swt.cocoa.macosx.*`) matching the host.
- Read start levels from `provisioning.properties`
  (`osgi.bundle.startlevel.<n>`), otherwise use the defaults in 3.5.
- Reject bundles with `Bundle-NativeCode` for another OS.

### config.ini minimum

```
osgi.bundles=<reference:file entries>
osgi.bundles.defaultStartLevel=5
osgi.install.area=file:<BW>/system/hotfix/lib/common
osgi.framework=file:<BW>/system/lib/common/org.eclipse.osgi_<version>.jar
osgi.configuration.cascaded=false
```

### Required VM arguments

```
-Dbw.appnode=BWEclipseAppNode
-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE=com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry
-Dosgi.bundles.defaultStartLevel=5
-Dosgi.compatibility.bootdelegation=true
-Dosgi.contextClassLoaderParent=ext
-Dosgi.parentClassloader=ext
-Dorg.osgi.framework.startlevel.beginning=10
-Declipse.ignoreApp=true
-Dosgi.noShutdown=true
-Dorg.osgi.service.http.port=<port>
-DTIBCO_HOME=<TIBCO_HOME>
-DBW_HOME=<TIBCO_HOME>/bw/<version>
-Dlogback.configurationFile=<BW>/config/design/logback/logback.xml
--add-opens/--add-exports as in the BW launch template
```

### Readiness detection

Wait for both:

```
TIBCO-THOR-FRWK-300006: Started BW Application [<app name>
```

and treat `TIBCO-THOR-FRWK-300019 ... impaired` as a failure signal (print the
reason). Do not treat another application's start as success.

### Reference implementation

`palettekit/engine.py` in this repository already implements:

- Studio launch reuse and app substitution
- bundle discovery and de-duplication
- config/data isolation
- readiness matching per application
- OSGi command and `/bwut` test execution
- EMF bootstrap

`bw-test-cli/bwtestctl` (another TIBCO CLI) is a good reference for the
plan/run/mock-engine command split and the OSGi REST control API.

### Testing plan

1. Unit tests: config generation, bundle de-dupe, start-level map, readiness
   parsing, app-name matching (see `tests/test_engine.py`).
2. Mock engine test: a fake engine prints the ready token and serves the OSGi
   and `/bwut` endpoints; assert the CLI drives it correctly.
3. Real engine test: GraphQL demo + mock GraphQL server; assert
   `Started BW Application` and `status=200` in the activity output.
4. Minimal-set test: assert the bundle count stays under an agreed budget.

### Hand-off checklist

- [ ] `palettekit engine --help` documents every option in section 4.1
- [ ] unit tests for the pieces above
- [ ] one real end-to-end run recorded in the PR
- [ ] minimal bundle count reported
- [ ] `docs/ENGINE.md` status table updated
- [ ] no secrets in configs or logs
