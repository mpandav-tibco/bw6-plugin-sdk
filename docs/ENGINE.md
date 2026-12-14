# Headless engine

`palettekit engine` starts a real TIBCO BusinessWorks 6 engine, deploys a BW application and lets you drive it from the command line - no Business Studio GUI, no Maven, no domain database. PaletteKit does not ship an engine: it assembles a runtime, launches TIBCO's Equinox/BW bundles and manages the process lifecycle.

**Status: working end to end.** All eight acceptance criteria in this document are demonstrated, including deterministic application start, sync/starter/async activities, `.bwt` suites, OSGi console commands, clean exit and the JUnit 5 extension. [ENGINE-HANDOFF.md](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/ENGINE-HANDOFF.md) records the root causes that made it work and the risks that remain.

## Architecture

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

The implementation is split across `palettekit/engine.py` (facade), `engine_discovery.py`, `engine_config.py`, `engine_launch.py`, `engine_control.py` and `engine_suite.py`.

### Runtime sources

| Source | How to select | Status |
|---|---|---|
| Studio launch configuration (`BWApplication.launch`, `config.ini`, `dev.properties`) | `--studio-launch` | implemented; the most fully resolved source on a developer machine |
| BW installation bundle pool + workspace projects | default (no `--studio-launch`) | implemented |
| AppNode config, Maven project, `BW_HOME` scan | - | discovery hooks exist, not wired into the CLI |

Reusing Studio's resolved configuration is an implementation convenience, not part of the user contract. A smaller AppNode-derived bundle set remains a design goal rather than the default.

## Usage

```bash
palettekit engine --bw-home "$BW_HOME" \
  --workspace /path/to/studio-workspace --studio-launch \
  --app <bw-module> --app <bw-application> \
  --osgi-command "ss com.acme" \
  --suite-xml Tests/MyTestSuite.xml --report-out build/report.xml
```

| Option | Meaning |
|---|---|
| `--bw-home` / `BW_HOME` | TIBCO home containing the BW installation (required) |
| `-w, --workspace` | Studio workspace with the BW projects and, for Studio mode, the launch config |
| `--app` | BW module or `.application` project directory (repeatable; project names relative to `--workspace` also work) |
| `--studio-launch` | reuse the launch configuration Studio generated |
| `--port` | HTTP/OSGi console port (default 8090) |
| `--timeout` | seconds to wait for the application (default 300) |
| `--osgi-command` | OSGi command to run after startup (repeatable) |
| `--suite-xml` / `--report-out` | `.bwt` suite XML posted to `/bwut/tests/runtest` and where to write the report |
| `--keep` | leave the engine running |
| `--test-mode` | run in BW test mode (implied by `--suite-xml`); see below |
| `--config-dir`, `--custom-args-file`, `--keep-config` | generated config/log location, extra JVM arguments, retain config after exit |

**Test mode and process starters.** BW's test mode (`engine.test.mode`) makes the engine run processes only when the `/bwut` test runner asks for them, so timers and listeners never fire. A plain `palettekit engine` run therefore leaves it off and process starters work; `--suite-xml` and `--test-mode` turn it on together with `bw.mavenTesting.enabled`, which is what registers `/bwut`. On BW 6.13 the runner then answers `Cannot invoke "com.tibco.bx.api.BxSystem.getContext()" because "this.system" is null`, so `.bwt` suites do not run there yet (see [support-matrix.md](support-matrix.md)).

`palettekit test` wraps the same engine for a descriptor's `demo.appDir`: it finds the BW module/application, generates a suite from the module's `Tests/*.bwt` files (or accepts `--suite-xml`), and either runs it or prints Maven/Studio instructions (`--dry-run`, or no BW installation). `extensions/junit5` starts and stops the engine around a JUnit 5 test class.

Exit codes: `0` started (and tests passed), `1` application did not start, `2` configuration error or test execution failed, `130` interrupted with Ctrl+C.

## Runtime assembly

### Local Equinox mode

The engine runs a plain Equinox JVM in local mode: no Domain database, no `bwagent`, no `bwadmin` deployment step and no persisted AppSpace/AppNode state.

### Application selection

`--app` projects are staged and substituted into the runtime configuration. Without `--app`, the workspace projects are used. The application name used for readiness matching is the `.application` project name (for example `GraphQLDemo.application`).

### Palette discovery

Installed palettes are read from `<BW_HOME>/bw/<version>/ext/palettes/*.link`; every bundle under `<palette>/runtime/plugins` is included, de-duplicated by `Bundle-SymbolicName` (first occurrence wins), and the palette's `lib/bwextension.ini` layout is left untouched.

### EMF package registry bootstrap

BW's BPEL process deserialization needs every generated EMF package in `EPackage.Registry`; Studio normally provides this, a bare Equinox runtime does not. The bootstrap:

- runs synchronously at start level 1 (a background thread races with BPEL deserialization, and a failed EMF class init cannot be retried),
- registers `org.eclipse.wst.wsdl.WSDLPackage` first, then BW core packages (`bwext`, `bwproperty`, `activityconfig`, ...),
- does **not** eagerly initialize `BwbpelPackage` (it depends on the others and is initialized lazily by BW),
- logs unresolved package URIs instead of failing silently.

The engine sets `-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE=com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry`. That registry resolves through an OSGi bundle thread-local when available and otherwise falls back to a plain singleton registry; the bootstrap populates both the singleton and the per-bundle registry map. The application module bundle also imports `org.eclipse.wst.wsdl` and requires `com.tibco.bw.core.model`, so its own EMF registry closure contains the BPEL/WSDL packages.

### Start levels

- default start level 5
- `com.tibco.tpcl.javax.osgi.factories` at 1
- `com.tibco.bw.thor.runtime.tools` and `org.eclipse.equinox.common` at 2
- `com.tibco.neo.eclipse.support.osgi` at 3
- framework beginning start level 10
- application project bundles started

## Control and test APIs

Once ready, the engine exposes the BW HTTP endpoints used by the Maven plugin:

- OSGi console: `GET /bw/framework.json/osgi?command=<cmd>`
- test debug: `GET /bwut/tests/enabledebug`
- test execution: `POST /bwut/tests/runtest` with the `TestSuiteDTO` XML

`--osgi-command` and `--suite-xml` map directly to these. The suite XML is generated from `.bwt` files (`engine_suite.py`) and the `TestSuiteResultDTO` report is written to `--report-out` or stdout.

## Acceptance criteria

| # | Criterion | Status |
|---|---|---|
| 1 | `palettekit engine --bw-home "$BW_HOME" --app GraphQLDemo --app GraphQLDemo.application` prints `Started BW Application [GraphQLDemo...]` | done, deterministic over repeated runs |
| 2 | GraphQL Query executes against the mock endpoint and output contains `status=200` | done (`POST /graphql 200`) |
| 3 | `--osgi-command "ss com.acme.bw.graphql"` returns bundle state | done |
| 4 | A `.bwt` suite runs through `/bwut/tests/runtest` and produces a report | done (`TestSuiteResultDTO`) |
| 5 | Engine exits within 10 seconds of Ctrl+C or completion | done |
| 6 | Same command works for starter and async activities | done (`TimerEventSource`, GraphQL async request with shared resource) |
| 7 | No Maven and no Business Studio GUI required at run time | done |
| 8 | JUnit 5 extension can start and stop the engine | done (`extensions/junit5`) |

## Known risks

- multiple bundle versions with the same symbolic name from palette/hotfix directories
- start-level ordering of BW framework bundles
- port 8090 collisions with a running Studio or mock server
- stale workspace launch configurations after a palette upgrade; the engine should detect and report this
- Java 17 module access: the launch template must keep the `--add-opens`/`--add-exports` flags from the BW launch template, otherwise JAXB initialization fails and `/bwut/tests/runtest` returns HTTP 500

## Implementation notes

### Bundle resolution rules

- de-duplicate by `Bundle-SymbolicName` (strip `;singleton:=true`)
- prefer the highest version, except that `system/hotfix` wins over `system`
- keep platform fragments (`org.eclipse.swt.cocoa.macosx.*`) matching the host
- read start levels from `provisioning.properties` (`osgi.bundle.startlevel.<n>`), otherwise use the defaults above
- reject bundles with `Bundle-NativeCode` for another OS

### `config.ini` minimum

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

Wait for both a `TIBCO-THOR-FRWK-300006: Started BW Application [<app name>` line and the absence of `TIBCO-THOR-FRWK-300019 ... impaired` (print the reason on impairment). Another application's start line is not success.

### Operational notes

- Temporary configuration directories are isolated per run; re-runs use fresh `org.eclipse.osgi` storage and concurrent runs need different ports/config dirs.
- The JVM is terminated on timeout, Ctrl+C, test completion or error; `--keep` prints the PID and console URL.
- Bind to localhost only, do not persist credentials and log no passwords.
- BW 6.8+ (6.12 validated) with Business Studio 4.x; the launcher/JRE discovery has macOS, Linux and Windows branches, but only macOS aarch64 is validated.
- Cold start is in the same order of magnitude as Studio's own launch (tens of seconds).

Unit tests cover config generation, bundle de-duplication, start-level maps, readiness parsing and application-name matching (`tests/test_engine*.py`).
