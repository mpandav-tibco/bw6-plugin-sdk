# PaletteKit

PaletteKit is a descriptor-driven SDK for building TIBCO BusinessWorks 6 palettes. One `palette.yaml` plus the `palettekit` CLI replaces the PDK wizard, target-platform setup and child-Studio choreography: it generates the Eclipse design/model/runtime bundles, compiles and publishes them, installs the palette into Business Studio, and runs the result in a headless BW engine.

> **Status:** working prototype, verified on BW6 6.12 / Business Studio 4.0
> (macOS aarch64). It generates multi-activity palettes (starter/sync/async,
> inline/dynamic schemas, shared resources), installs them into Studio, ships
> GraphQL and shared-resource examples, and runs BW applications headlessly end
> to end.
>
> New here? Start with the [user guide](docs/USER_GUIDE.md).

## Why

| Today with the BW6 PDK | With PaletteKit |
|---|---|
| Eclipse wizard inside Business Studio | one declarative YAML |
| design + model + runtime × plugin + feature projects edited by hand | generated from templates |
| target platform / child Studio / two imports | `palettekit install` (same p2 mechanism as TIBCO's installer) |
| no CLI, no CI path | `palettekit build` works headlessly |
| failures found late in Studio | build-time verification of known integration traps |

The internals stay PDK-compatible: the generated palette is the same Eclipse/OSGi bundle structure Studio expects. The SDK layer hides it.

## Quick start

```bash
cd palettekit

# render Eclipse projects only
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o examples/demo-tools/build

# render + compile + jar + publish p2 + build the demo zip
./bin/palettekit build -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build --bw-home "$BW_HOME" --no-install

# install the palette into BW6 and Business Studio
./bin/palettekit install -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build --bw-home "$BW_HOME"
```

Set `BW_HOME` instead of passing `--bw-home` if preferred. `palettekit init my-tools`
creates a starter descriptor for a new palette.

## Descriptor

`palette.yaml` is the single source of truth for a palette.

```yaml
palette:
  name: DemoTools
  displayName: Demo Tools
  package: com.acme.bw.demotools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.0.0
  provider: ACME Corp

activities:
  - name: PriceOrder
    description: Prices an order with line items, discounts, tax and shipping.
    property:
      name: taxRate
      label: Tax Rate (%)
      type: string
      default: "8.25"
      tooltip: Sales tax percentage applied to the discounted subtotal.
```

A palette can contain multiple activities - `sync`, `async` or `starter`
(event source) - each with inline or dynamic schemas, plus shared resources.
Input, output and fault schemas are declared in the same descriptor and
generated as XSD. The full vocabulary is in
[`docs/DESCRIPTOR.md`](docs/DESCRIPTOR.md).

`examples/demo-tools` contains `PriceOrder`, a connector-shaped activity with
structured input/output/fault schemas, a General-tab property and real pricing
logic (in `examples/demo-tools/logic/`, your code, never overwritten). The [demo script](docs/DEMO.md) shows the expected values.

## Dynamic Input/Output Editors

Every generated activity also gets **Input Editor** and **Output Editor** tabs,
using BW's own `AbstractInlineSchemaSection` + `SimpleSchemaTreeField`
framework. The selected root element is stored as a QName in the activity
model (`InputElementQName`, `OutputElementQName`) and `ActivitySignature`
resolves it with `ModelHelper.getXSDElementByQName(...)`, falling back to the
static descriptor schema only when nothing is selected. The runtime activity is
still responsible for honouring a custom element.

The select-root dialog, add/remove actions and QName round-trip are verified in
Business Studio. The full recipe and its pitfalls are in
[`docs/LESSONS.md`](docs/LESSONS.md).

## CLI

`palettekit --help` lists every command; the generated
[CLI reference](docs/CLI.md) documents each option. Common options are
`-d/--descriptor`, `-o/--out` and `--bw-home` (or `BW_HOME`).

| Command | What it does |
|---|---|
| `plan` / `validate` | show the generation plan / check a descriptor |
| `generate` | render the design/model/runtime Eclipse projects |
| `build` | generate, compile, jar, publish the p2 repo, assemble the demo zip |
| `install` / `uninstall` / `repair` | manage the palette in BW6 and Studio |
| `engine` / `test` | run a BW application or its `.bwt` suite headlessly |
| `dev` | rebuild/reinstall when descriptor or templates change |
| `ui` | open the browser-based descriptor designer |

## SDK mode

The descriptor already understands a full palette - multiple activities,
`starter`/`sync`/`async`, inline or dynamic schemas and shared resources:

```bash
./bin/palettekit plan -d examples/sdk-palette/palette.yaml
```

`build` generates all activities in the descriptor as independent bundles and
merges them into one palette. Each shared resource gets its own
model/design/runtime feature set. The product design and roadmap are in
[`docs/SDK.md`](docs/SDK.md).

## What gets generated

```
build/workspace/
  <pkg>.palette.<name>.design/          palette drawer, activity types, signatures,
                                       property sections, input/output XSD
  <pkg>.palette.<name>.model/           EMF activity configuration model
  <pkg>.palette.<name>.runtime/         typed input/output, activity base class, SCR component,
                                       and a copy of your logic/ classes
  <pkg>.palette.<name>.{design,model,runtime}.feature/
                                       feature definitions
  <pkg>.sharedresource.<sr>.{model,design,runtime}/
                                       per shared resource (plus features)

build/dist/
  palette/<version>/                   installable palette (design, runtime, p2 repo)
  demo/                                Studio projects + sample BW application
  <Name>-<version>.zip                 shareable package
```

`palettekit build` verifies the generated workspace and palette before
finishing and fails on known BW integration traps: unresolved template
placeholders or `.qualifier` values, duplicate global XSD elements, SCR factory
PIDs that do not match BW's ActivityManager filter, `ActivityTypeConfigEMF`
references to a missing ecore class/namespace, a runtime palette missing the
model or runtime bundle, and missing `lib/bwextension.ini` or p2 features.
[`docs/LESSONS.md`](docs/LESSONS.md) maps each trap to its fix.

## Install pipeline

`palettekit install` performs the same operations as TIBCO's installer for an
external palette:

1. copy the palette to `<BW_HOME>/bw/palettes/<name>/<version>/`
2. write `<BW_HOME>/bw/<version>/ext/palettes/<package>.<name>.link`
3. uninstall the previous version and p2-install the new one into the Studio
   profile (each build gets a fresh timestamp qualifier)
4. re-run BW's `setup-bwthor-launch` so Studio's runtime target and launch
   configuration include the palette's runtime bundles

p2 profile changes are not fully transactional. See the
[install/repair runbook](docs/install-repair-runbook.md) for recovery.

## Verified

The design-time, runtime and headless-engine paths all work on BW6 6.12 /
Business Studio 4.0: palette install and activity visibility in Studio,
structured activity execution, and headless engine runs with sync, starter and
async activities, `.bwt` suites, OSGi console commands, clean exit and the
JUnit 5 extension. Details are in [DEMO.md](docs/DEMO.md),
[SDK-VALIDATION.md](docs/SDK-VALIDATION.md) and [ENGINE.md](docs/ENGINE.md).

## Limitations / roadmap

PaletteKit is a working prototype, not a released product. The authoritative
lists are kept in one place each:

- **Limitations** - supported platforms, Studio run coverage, optional
  dependencies and packaging: [docs/support-matrix.md](docs/support-matrix.md)
- **Roadmap** - open SDK work (Studio run matrix, dev hot reload, distribution,
  PDK import): [docs/SDK.md#roadmap](docs/SDK.md#roadmap)
- **Engine risks** - bundle/start-level ordering, port collisions and stale
  launch configs: [docs/ENGINE.md#known-risks](docs/ENGINE.md#known-risks)

## Documentation

Full index: [`docs/README.md`](docs/README.md). Start with:

- [User guide](docs/USER_GUIDE.md)
- [Descriptor reference](docs/DESCRIPTOR.md)
- [CLI reference](docs/CLI.md)
- [Architecture](docs/ARCHITECTURE.md)

## Layout

```
bin/palettekit                  CLI entry point
palettekit/                     Python package: descriptor, generators, build/install,
                                headless engine, designer UI
  templates/                    Eclipse project templates and runtime variants
examples/                       demo palettes, SDK descriptor, GraphQL and shared-resource examples
extensions/junit5/              JUnit 5 engine test extension
tests/                          unittest suite
docs/                           documentation (see docs/README.md)
Makefile                        test / generate / build / install shortcuts
pyproject.toml                  package metadata and palettekit entry point
```

The module map is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
