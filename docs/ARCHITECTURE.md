# Architecture

How a descriptor becomes an installed palette, and which module owns each step.

## Pipeline

```
palette.yaml
   │
   ▼
descriptor/     ──►  generator.py  ──►  build/workspace/
                       │                  design / model / runtime
                       │                  plugins + features
                       │                  (+ palettekit/sharedresource/
                       │                     for shared resources)
                       ▼
                  schema.py            XSD for input / output / fault
                  logic_codegen.py     typed Input/Output POJOs + <Activity>ActivityBase;
                                       the user-owned class is kept in <descriptor dir>/logic/
   │
   ▼
build.py
   ├─ compile with the JDK shipped in BW6
   ├─ jar bundles and features
   ├─ publish p2 repo (Eclipse FeaturesAndBundlesPublisher)
   └─ assemble palette
        design/  runtime/  p2repos/  lib/bwextension.ini
   │
   ├──► install (install.py)
   │      ├─ copy to <BW_HOME>/bw/palettes/<name>/<version>/
   │      ├─ write <BW_HOME>/bw/<version>/ext/palettes/<pkg>.<name>.link
   │      ├─ p2 uninstall previous version + p2 install new version
   │      └─ run BW's setup-bwthor-launch Ant target
   │
   └──► engine (engine.py + engine_*.py)
          ├─ reuse a Studio launch config or assemble a runtime from the workspace
          ├─ start Equinox/BW, wait for the application
          ├─ OSGi console + /bwut test execution
          └─ stop cleanly

Business Studio (design time)  +  BW app node / headless engine (runtime)
```

## Modules

| Module | Responsibility |
|---|---|
| `palettekit/descriptor/` | parse and validate `palette.yaml` into dataclasses |
| `palettekit/descriptor_schema.py` | JSON Schema and semantic validation for descriptors |
| `palettekit/inheritance.py` | resolve `abstract`/`extends` activity and shared-resource templates on the raw descriptor mappings, before validation |
| `palettekit/schema.py` | generate the activity XSD from field definitions |
| `palettekit/schema_import.py` | import `inputSchema`/`outputSchema`/`faultSchema` fields from a local XSD element or WSDL message/element into the inline field model |
| `palettekit/generator.py` | render the Eclipse project tree from templates, relocate Java sources by package, generate icons and the XSD |
| `palettekit/generator_sections/` (package) | generate General/Advanced/editor property sections (the Advanced section and its `plugin.xml` registration only when the activity declares `tab: advanced` properties) |
| `palettekit/icons.py` | validate descriptor `icon` PNGs at load time and derive the palette/activity/shared-resource bundle icon variants at generation (Pillow when installed, stdlib fallback) |
| `palettekit/custom_tabs.py` | hand-written custom property tabs: the `logic/design/` section skeleton (user-owned, created once) and the `plugin.xml`/`plugin.properties` fragments registering each custom tab |
| `palettekit/sharedresource/custom_sections.py` | hand-written custom shared-resource sections: the `logic/design/` section skeleton (user-owned, created once) copied into the SR design bundle and registered by the generated form page |
| `palettekit/sharedresource/test_connection.py` | shared-resource `testConnection`: the generated button/result-label section and `TestResult` in the SR design bundle, plus the user-owned `logic/design/<Resource>ConnectionTester.java` stub (created once) it calls off the UI thread |
| `palettekit/property_buttons.py` | `button` activity properties (not model attributes): the user-owned `logic/design/<Activity><Property>ButtonHandler.java` click-handler stub (created once, table-driven handler specs) copied into the design bundle |
| `palettekit/generator_model.py` | generate EMF model artifacts |
| `palettekit/render_model.py` | normalized render model shared by the generators |
| `palettekit/java_emitter.py` | small Java source emitter used by the generators |
| `palettekit/runtime_templates.py` | runtime activity sources (typed logic for generic sync/async/starter activities; no connector-specific code) |
| `palettekit/logic_codegen.py` / `palettekit/logic_codegen_async.py` | generated `<Activity>Input`/`<Activity>Output` beans, `<Activity>ActivityBase` plumbing and user-owned stubs for sync, resp. async (`<Activity>Job`) and starter (`emit`) activities |
| `palettekit/sdk_generator.py` | render each activity of a palette, merge the renders into one design bundle, one model bundle and one runtime bundle, and keep two features (design, model) |
| `palettekit/sharedresource/` (package) | generate shared-resource model/design/runtime bundles and features |
| `palettekit/sharedresource/sections/` (package) | shared-resource design-time editor sections (fields, pages, tables, conditional rules) |
| `palettekit/sharedresource_generator.py` | compatibility shim re-exporting `generate_shared_resources` from `palettekit.sharedresource` |
| `palettekit/build.py` | javac, jar, p2 publish, palette assembly, EMF codegen orchestration |
| `palettekit/install.py` | p2 install/uninstall, target refresh, install report, repair; `install --package` verifies a package zip and reuses this flow |
| `palettekit/packaging.py` | deterministic single-file distribution zip (`palettekit package`) from a finished build: palette payload, generated `install/` installer templates, `MANIFEST.json`/`SHA256SUMS`; zip verification/extraction |
| `palettekit/verify.py` | fail-fast checks for known BW integration traps |
| `palettekit/output.py` | user-facing output (info/plain/err) so library code never calls print directly |
| `palettekit/plan.py` | human-readable generation plan for a descriptor |
| `palettekit/docgen/` (package) | render the static HTML user guide (`palettekit docs`; `build` writes it into the palette distribution's `doc/` folder) |
| `palettekit/help_bundle.py` | generate the palette-level Studio help bundle (`<package>.palette.<name>.help`: Eclipse TOC/contexts over the docgen pages, `BWContextHelp` registration for the BW Help view, design-feature membership); `build` substitutes the palette-doc URL token once `--bw-home` is known |
| `palettekit/doctor.py` | BW/Studio installation preflight checks |
| `palettekit/bwinstall.py` | locate BW/Studio directories inside a TIBCO home |
| `palettekit/scaffold.py` | create a starter descriptor/project |
| `palettekit/manifest.py` | OSGi manifest read/merge/write helpers |
| `palettekit/engine.py` | headless engine facade |
| `palettekit/engine_discovery.py` | find BW, launcher, JRE, Studio sources and projects |
| `palettekit/engine_config.py` | build `config.ini`/`dev.properties`, stage app projects, EMF bootstrap |
| `palettekit/engine_launch.py` | VM arguments, launcher command and start levels |
| `palettekit/engine_control.py` | readiness detection, OSGi console and `/bwut` HTTP control |
| `palettekit/engine_suite.py` | turn `.bwt` files into the engine's `TestSuiteDTO` XML |
| `palettekit/engine_test.py` | `palettekit test` command |
| `palettekit/bwdesign/` (package) | drive BW's headless design-time console (`bwdesign`) to create, configure, validate and export the demo BW application |
| `palettekit/unit_test/` (package) | generated per-activity JUnit tests under `logic/test/` (created once) and the engine-free `palettekit test --unit` runner (workspace build reuse, JUnit jars from BW, Platform Launcher runner) |
| `palettekit/cliref.py` | render the CLI reference from argparse |
| `palettekit/cli.py` | CLI entrypoint (`init`, `validate`, `plan`, `generate`, `docs`, `build`, `install`, `package`, `uninstall`, `repair`, `dev`, `engine`, `test`, `ui`, `mcp`, `doctor`, `clean`, `schema`, `reference`) |
| `palettekit/studio_ui.py` | provision an isolated Business Studio copy and run SWTBot UI tests in it |
| `palettekit/ui/` | local designer server and frontend (`server.py` is a facade over `http_server.py`, `documents.py`, `roundtrip.py`, `preview.py`, `files.py`, `catalog.py`, `jobs.py`) |
| `palettekit/mcp_server.py` | MCP server over stdio for AI clients (`palettekit mcp`): descriptor read/write/validate, designer preview, plan, generate, build, install, test |

## Generated projects

For palette `com.acme.bw.demotools` with activities `PriceOrder` and `RefundOrder`:

```
com.acme.bw.demotools.palette.demotools.design                    one
com.acme.bw.demotools.palette.demotools.design.feature            one
com.acme.bw.demotools.palette.demotools.model                     one
com.acme.bw.demotools.palette.demotools.model.feature             one
com.acme.bw.demotools.palette.demotools.runtime                   one
```

A palette has exactly one design bundle, one model bundle and one runtime
bundle, whatever the number of activities: BW resolves a palette by one
capability name and Studio/AppNode wires one runtime bundle per palette. The
design bundle registers every activity; every activity keeps its own Java
package inside it and its own ecore nsURI inside the merged model bundle
(`.../PriceOrder`, `.../RefundOrder`) and its own SCR component descriptor
inside the merged runtime bundle.

The palette has two features: `design.feature` (design bundle, plus the help
bundle when generated) and `model.feature` (model and runtime bundles). The
model feature ships with the runtime palette; there is no runtime feature.

Shared resources add a parallel `<package>.sharedresource.<name>.{model,design,runtime}` set with a design feature and a model feature (model + runtime bundles).

Each palette also gets one help bundle, `<package>.palette.<name>.help` (no Java): the docgen pages with an Eclipse help TOC/contexts registration and the BW `BWContextHelp` plugin for per-activity topics in the BW Help view; it is a member of the design feature so the normal p2 install carries it into Studio (see [HELP-INTEGRATION.md](HELP-INTEGRATION.md)).

- **design**: palette drawer (declared once), activity type, signature, property sections, XSD, editor sections - every activity in one bundle
- **model**: EMF activity configuration model (`ecore`, `genmodel`, generated code) for every activity
- **runtime**: activity implementations and one SCR component per activity

The model bundle is installed both at design time and at runtime; it provides `com.tibco.bw.model; name=bw.<palette>`, while the runtime bundle provides the `com.tibco.bw.palette; name=bw.<palette>` capability the BW module requires.

## Extension points used in Studio

| Bundle | Extension |
|---|---|
| design | `com.tibco.bw.design.Palette`, `ActivityType`, `ActivitySignature`, `ActivityTypeConfigEMF`, `propertySections` |
| model | `org.eclipse.emf.ecore.generated_package`, `com.tibco.bw.model.ActivityIcon` |
| runtime | OSGi SCR component (`OSGI-INF/<activity>.xml`) |

## Where to extend

- new descriptor features -> `descriptor/`, `descriptor_schema.py` + `docs/DESCRIPTOR.md`
- new generated schema shapes -> `schema.py` + `tests/test_schema.py`
- new integration checks -> `verify.py`
- install/Studio behaviour -> `install.py` / `build.py`
- engine behaviour -> `engine*.py` + `tests/test_engine*.py`
- shared-resource shapes -> `palettekit/sharedresource/`
- project scaffolding -> `palettekit/templates/palette/`

## Golden tests

`tests/test_snapshots.py` generates every example in a temporary copy and compares it with `tests/golden` (harness in `tests/golden_support.py`). Two tiers:

1. a manifest of `sha256  relative/path` for every generated file, so any change anywhere is caught;
2. full-text snapshots of the high-signal files (manifests, `plugin.xml`, XSDs, typed input/output/activity classes and the runtime activity class; for the large examples one representative file per kind), so a failure is a readable unified diff.

Text is compared after normalising CRLF to LF, PNGs are hashed only, and `.gitattributes` keeps the goldens LF on every checkout. `generate` writes logic stubs next to the descriptor, which is why the tests always work on a copy: `examples/` is never modified.

After an intentional generator change:

```bash
UPDATE_GOLDEN=1 python3 -m unittest tests.test_snapshots
```

Then review the golden diff like any other code change.
