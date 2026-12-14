# Headless engine

`palettekit engine` starts a real TIBCO BusinessWorks 6 engine, deploys a BW application and lets you drive it from the command line - no Business Studio GUI, no Maven, no domain database. PaletteKit does not ship an engine: it assembles a runtime, launches TIBCO's Equinox/BW bundles and manages the process lifecycle.

**Status: working end to end.** All eight acceptance criteria in this document are demonstrated, including deterministic application start, sync/starter/async activities, `.bwt` suites, OSGi console commands, clean exit and the JUnit 5 extension. `.bwt` suites on BW 6.13 are the known exception (see [Known risks](#known-risks) and [support-matrix.md](support-matrix.md)).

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

The engine is driven through the CLI: `palettekit engine` for a BW application,
`palettekit test` for a descriptor's demo application and the JUnit 5 extension
for tests. The command options, exit codes and platform notes are documented for
users in
[running-and-testing.md](running-and-testing.md#running-the-engine-directly);
[Test mode](#test-mode) below explains what `--test-mode` does to the engine.

## Runtime assembly

### Local Equinox mode

The engine runs a plain Equinox JVM in local mode: no Domain database, no `bwagent`, no `bwadmin` deployment step and no persisted AppSpace/AppNode state.

### Application selection

`--app` projects are staged and substituted into the runtime configuration. Without `--app`, the workspace projects are used. The application name used for readiness matching is the `.application` project name (for example `GraphQLDemo.application`).

### Test mode

BW's test mode (`engine.test.mode`) makes the engine run processes only when the
`/bwut` test runner asks for them, so timers and listeners never fire. A plain
`palettekit engine` run leaves it off and process starters work; `--suite-xml`
and `--test-mode` turn it on together with `bw.mavenTesting.enabled`, which is
what registers `/bwut`. On BW 6.13 the runner cannot execute suites yet (see
[support-matrix.md](support-matrix.md)).

### Palette discovery

Installed palettes are read from `<BW_HOME>/bw/<version>/ext/palettes/*.link`; every bundle under `<palette>/runtime/plugins` is included, de-duplicated by `Bundle-SymbolicName` (first occurrence wins), and the palette's `lib/bwextension.ini` layout is left untouched.

### EMF package registry bootstrap

The original failure was BPEL deserialization during application deployment:

```
TIBCO-BW-FRWK-500010: Unable to deserialize BW Process from resource
Caused by: ExceptionInInitializerError
Caused by: NullPointerException: Cannot invoke WSDLPackage.getExtensibilityElement()
  because "theWSDLPackage" is null
    at BwbpelPackageImpl.initializePackageContents(...)
```

Once `BwbpelPackage` fails static initialization it is permanently broken for
that JVM, so every later attempt fails with `NoClassDefFoundError`. Three things
had to be right: this bootstrap, the module bundle wiring described below, and
Java 17 module access in [Required VM arguments](#required-vm-arguments).
Earlier approaches that did not fix it (the full Studio bundle pool, the AppNode
bundle set, an import-closure resolver, scanning `plugin.xml` for packages,
registering only a few known packages) are in git history.

BW's BPEL process deserialization needs every generated EMF package in `EPackage.Registry`; Studio normally provides this, a bare Equinox runtime does not. The bootstrap:

- runs synchronously at start level 1 (a background thread races with BPEL deserialization, and a failed EMF class init cannot be retried),
- registers `org.eclipse.wst.wsdl.WSDLPackage` first, then BW core packages (`bwext`, `bwproperty`, `activityconfig`, ...),
- does **not** eagerly initialize `BwbpelPackage` (it depends on the others and is initialized lazily by BW),
- logs unresolved package URIs instead of failing silently.

The engine points the EMF registry at `OSGiEnabledPackageRegistry` (see [Required VM arguments](#required-vm-arguments)). That registry resolves through an OSGi bundle thread-local when available and otherwise falls back to a plain singleton registry; the bootstrap populates both the singleton and the per-bundle registry map. The application module bundle is staged with `Import-Package: org.eclipse.wst.wsdl` and `Require-Bundle: com.tibco.bw.core.model`, so its own EMF registry closure contains the BPEL/WSDL packages.

TIBCO bundles involved: `com.tibco.bw.thor.equinox.env` provides `org.eclipse.core.runtime`, `com.tibco.tpcl.org.eclipse.wst.subset` provides `org.eclipse.wst.wsdl`, and `com.tibco.bw.core.model` contains `BwbpelPackageImpl`.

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
--add-opens/--add-exports as in the BW launch template (for example --add-opens=java.base/java.lang)
```

The `--add-opens`/`--add-exports` flags must match the BW launch template. Without them JAXB's `Injector` fails to initialize and `/bwut/tests/runtest` returns HTTP 500.

### Readiness detection

Wait for both a `TIBCO-THOR-FRWK-300006: Started BW Application [<app name>` line and the absence of `TIBCO-THOR-FRWK-300019 ... impaired` (print the reason on impairment). Another application's start line is not success.

### Operational notes

- Temporary configuration directories are isolated per run; re-runs use fresh `org.eclipse.osgi` storage and concurrent runs need different ports/config dirs.
- The JVM is terminated on timeout, Ctrl+C, test completion or error; `--keep` prints the PID and console URL.
- Bind to localhost only, do not persist credentials and log no passwords.
- BW 6.8+ with Business Studio 4.x; the launcher/JRE discovery has macOS, Linux and Windows branches. Current BW versions and validated platforms are tracked in [support-matrix.md](support-matrix.md).
- Cold start is in the same order of magnitude as Studio's own launch (tens of seconds).

Unit tests cover config generation, bundle de-duplication, start-level maps, readiness parsing and application-name matching (`tests/test_engine*.py`).
