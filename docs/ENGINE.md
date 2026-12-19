# Headless engine

`palettekit engine` starts a real TIBCO BusinessWorks 6 engine, deploys a BW application and lets you drive it from the command line - no Business Studio GUI, no Maven, no domain database. PaletteKit does not ship an engine: it assembles a runtime from an installed BW, launches TIBCO's Equinox/BW bundles and manages the process lifecycle.

Status: the eight acceptance criteria below were demonstrated during development. [support-matrix.md](support-matrix.md) is the authoritative list of what is validated on which platform and BW version.

## Architecture

`palettekit/engine.py` is the facade and CLI entrypoint; the implementation is split into:

| Module | Responsibility |
|---|---|
| `engine_discovery.py` | find the BW runtime, launcher and JRE |
| `engine_config.py` | assemble `config.ini` / `dev.properties`, bundle list and EMF bootstrap |
| `engine_launch.py` | build the java command line and spawn the JVM |
| `engine_control.py` | wait for readiness, OSGi/HTTP control, stop the process |
| `engine_suite.py` | turn `.bwt` files into the BWUT `TestSuiteDTO` XML |
| `engine_test.py` | the `palettekit test` command on top of the engine |

### Runtime sources

| Source | How to select | Status |
|---|---|---|
| Studio launch configuration (`BWApplication.launch`, `config.ini`, `dev.properties`) | `--studio-launch` | implemented; the most fully resolved source on a developer machine |
| BW installation bundle pool + workspace projects | default (no `--studio-launch`) | implemented |
| AppNode config, Maven project, `BW_HOME` scan | - | discovery hooks exist, not wired into the CLI |

Reusing Studio's resolved configuration is an implementation convenience, not part of the user contract. A smaller AppNode-derived bundle set remains a design goal rather than the default.

## Runtime assembly

### Local Equinox mode

The engine runs a plain Equinox JVM in local mode: no Domain database, no `bwagent`, no `bwadmin` deployment step and no persisted AppSpace/AppNode state.

### Application selection

`--app` projects are staged and substituted into the runtime configuration. Without `--app`, the workspace projects are used. Readiness matching compares against the basename of every `--app` project directory, module and `.application` alike (see [Readiness detection](#readiness-detection)).

### Test mode

BW's test mode (`engine.test.mode`) makes the engine run processes only when the
`/bwut` test runner asks for them, so timers and listeners never fire. A plain
`palettekit engine` run leaves it off and process starters work; `--suite-xml`
and `--test-mode` turn it on together with `bw.mavenTesting.enabled`, which is
what registers `/bwut`. On BW 6.13 the runner cannot execute suites yet (see
[support-matrix.md](support-matrix.md)).

### Palette discovery

Installed palettes are read from `<BW_HOME>/bw/<version>/ext/palettes/*.link`; every bundle under `<palette>/runtime/plugins` is included, de-duplicated by the bundle file-name base (`name_version...` -> `name`, first occurrence wins), and the palette's `lib/bwextension.ini` layout is left untouched.

### EMF package registry bootstrap

The original failure was BPEL deserialization during application deployment:

```
TIBCO-BW-FRWK-500010: Unable to deserialize BW Process from resource
Caused by: ExceptionInInitializerError
Caused by: NullPointerException: Cannot invoke WSDLPackage.getExtensibilityElement()
  because "theWSDLPackage" is null
    at BwbpelPackageImpl.initializePackageContents(...)
```

Once `BwbpelPackage` fails static initialization it is permanently broken for that JVM, so every later attempt fails with `NoClassDefFoundError`. Three things had to be right: this bootstrap, the module bundle wiring described below, and Java 17 module access in [Required VM arguments](#required-vm-arguments).

BW's BPEL process deserialization needs every generated EMF package in `EPackage.Registry`; Studio normally provides this, a bare Equinox runtime does not. The bootstrap:

- is appended to the bundle list with `@4:start` (start level 4), so its activator runs before the application bundles - a background thread races with BPEL deserialization, and a failed EMF class init cannot be retried,
- registers `org.eclipse.wst.wsdl.WSDLPackage` first, then BW core packages (`bwext`, `bwproperty`, `activityconfig`, ...),
- does **not** eagerly initialize `BwbpelPackage` (it depends on the others and is initialized lazily by BW),
- logs unresolved package URIs instead of failing silently.

The engine points the EMF registry at `OSGiEnabledPackageRegistry` (see [Required VM arguments](#required-vm-arguments)). That registry resolves through an OSGi bundle thread-local when available and otherwise falls back to a plain singleton registry; the bootstrap populates both the singleton and the per-bundle registry map. The application module bundle is staged with `Import-Package: org.eclipse.wst.wsdl` and `Require-Bundle: com.tibco.bw.core.model`, so its own EMF registry closure contains the BPEL/WSDL packages.

TIBCO bundles involved, as seen in the BW installations used so far: `com.tibco.bw.thor.equinox.env` provides `org.eclipse.core.runtime`, `com.tibco.tpcl.org.eclipse.wst.subset` provides `org.eclipse.wst.wsdl`, and `com.tibco.bw.core.model` contains `BwbpelPackageImpl`. Bundle names can differ between BW versions; see [support-matrix.md](support-matrix.md).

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

The criteria were demonstrated during development: deterministic application start, an activity against a mock endpoint, an OSGi command, a `.bwt` suite through `/bwut` producing a `TestSuiteResultDTO` report, exit within 10 s of Ctrl+C or completion, starter and async activities, no Maven or Studio GUI at run time, and the JUnit 5 extension (`extensions/junit5`). `.bwt` suites on BW 6.13 are the known exception; current platform status is in [support-matrix.md](support-matrix.md).

## Known risks

- multiple bundle versions with the same symbolic name from palette/hotfix directories
- start-level ordering of BW framework bundles
- port 8090 collisions with a running Studio or mock server
- stale workspace launch configurations after a palette upgrade; the engine should detect and report this

## Implementation notes

### Bundle resolution

`engine_config.add_plugins_from_dir` mirrors BW's `ConfigFileGenerator`: each plugin directory is read in sorted order, the bundle name is the file-name base before the first `_` (`com.acme.foo_1.2.3.jar` -> `com.acme.foo`), and the first occurrence wins. There is no version comparison, no platform-fragment filtering and no `Bundle-NativeCode` check, and start levels come from a fixed map of known TIBCO bundles (`_start_values_map`) rather than `provisioning.properties`; everything else gets `@start`. Palette bundles from `ext/palettes/*.link` follow the same rule when the engine assembles its own config; the Studio-launch path de-dupes by `Bundle-SymbolicName` instead.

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

`engine_control.wait_for_ready_app` returns as soon as a `TIBCO-THOR-FRWK-300006: Started BW Application` line appears, even when a `TIBCO-THOR-FRWK-300019 ... impaired` line came first. An impaired line is printed as `IMPAIRED: ...` but is not fatal by itself. Application names are matched against the basename of every `--app` project directory (module and `.application`), not only `.application` project names; another application's start line is not success.

### Operational notes

- Temporary configuration directories are isolated per run; re-runs use fresh `org.eclipse.osgi` storage and concurrent runs need different ports/config dirs.
- The JVM is terminated on timeout, Ctrl+C, test completion or error; `--keep` prints the PID and console URL.
- Bind to localhost only, do not persist credentials and log no passwords.
- The launcher/JRE discovery has macOS, Linux and Windows branches; validated BW versions and platforms are tracked in [support-matrix.md](support-matrix.md).
- Cold start is in the same order of magnitude as Studio's own launch (tens of seconds).

Unit tests cover config generation, bundle de-duplication, start-level maps, readiness parsing and application-name matching (`tests/test_engine*.py`).
