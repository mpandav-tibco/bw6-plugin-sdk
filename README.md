# PaletteKit

A descriptor-driven prototype for a simpler **TIBCO BusinessWorks 6 extension
SDK**, inspired by the Flogo SDK.

One `palette.yaml` + one CLI replaces the PDK wizard, target-platform setup and
child-Studio choreography.

> **Status:** SDK prototype, verified on BW6 6.12 / Business Studio 4.0
> (macOS aarch64). Generates multi-activity palettes (starter/sync/async,
> inline/dynamic schemas), installs them into Studio, and ships working
> GraphQL and shared-resource examples. The headless engine is still in
> progress.
>
> New here? Start with the [user guide](docs/USER_GUIDE.md).

---

## Why

| Today with the BW6 PDK | With PaletteKit |
|---|---|
| Eclipse wizard inside Business Studio | one declarative YAML |
| design + model + runtime × plugin + feature projects edited by hand | generated from templates |
| target platform / child Studio / two imports | `palettekit install` (same p2 mechanism as TIBCO's installer) |
| no CLI, no CI path | `palettekit build` works headlessly |
| failures found late in Studio | build-time verification of known integration traps |

The internals stay PDK-compatible: the generated palette is the same
Eclipse/OSGi bundle structure Studio expects. The SDK layer hides it.

---

## Quick start

```bash
cd palettekit

# render Eclipse projects only
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o examples/demo-tools/build

# render + compile + jar + publish p2 + build the demo zip
./bin/palettekit build -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build \
  --bw-home /Users/milindpandav/tibco_home/bw6/6.12 --no-install

# install the palette into BW6 and Business Studio
./bin/palettekit install -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build \
  --bw-home /Users/milindpandav/tibco_home/bw6/6.12
```

Set `BW_HOME` instead of passing `--bw-home` if preferred.

---

## Descriptor

`palette.yaml` is the single source of truth.

```yaml
palette:
  name: DemoTools
  displayName: Demo Tools
  package: com.acme.bw.demotools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.0.0
  provider: ACME Corp

demo:
  appDir: bwapp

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

A palette can contain **multiple activities** - `sync`, `async` or `starter`
(event source) - each with inline or dynamic schemas.

Input, output and fault schemas are declared in the same descriptor and
generated as XSD - see [`docs/DESCRIPTOR.md`](docs/DESCRIPTOR.md).

---

## The demo activity

`PriceOrder` is modelled like a real connector activity, not a toy echo:

| Aspect | Definition |
|---|---|
| **Input** | `orderId`, nested `customer` (`customerId`, `name`, enum `segment`), repeating `items/item` (`sku`, `quantity:int`, `unitPrice:decimal`), optional `discountCode`, nested `shipping` (`country`, `zip`, optional `express:boolean`) |
| **Output** | `orderId`, `customerSegment`, repeating `lineItems/lineItem` (+ `extendedPrice`), `subtotal`, `discount`, `tax`, `shipping`, `total`, `currency` |
| **Fault** | `errorCode`, `errorMsg`, optional `sku` |
| **Property** | `Tax Rate (%)` bound to the EMF activity model and edited in the General tab |
| **Logic** | validates line items, applies discount code + customer segment, computes tax and shipping, returns a structured priced order |

For the sample order the Studio run should produce:

```
subtotal 325.73  discount 48.86  tax 22.84  shipping 25.00  total 324.71
```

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

---

## CLI

| Command | What it does |
|---|---|
| `palettekit init` | create a starter `palette.yaml` |
| `palettekit doctor` | check the BW/Studio installation and palette links |
| `palettekit plan` | show the generation plan for a descriptor (activities, kinds, schema modes, resources) |
| `palettekit generate` | render the design/model/runtime Eclipse projects |
| `palettekit build` | generate, compile, jar, publish the p2 repo, assemble the demo zip |
| `palettekit install` | copy the palette into BW6, write the palette link, install/refresh Studio |
| `palettekit uninstall` | remove the palette from Studio (optionally purge files) |
| `palettekit dev` | rebuild/reinstall when descriptor or templates change |
| `palettekit engine` | run a BW application in a local headless engine |
| `palettekit test` | run the descriptor's demo app `.bwt` tests through the engine (or print Maven/Studio instructions) |
| `palettekit clean` | delete build output |

Common options: `-d/--descriptor`, `-o/--out`, `--bw-home`.

## SDK mode

The descriptor already understands a full palette - multiple activities,
`starter`/`sync`/`async`, inline or dynamic schemas and shared resources:

```bash
./bin/palettekit plan -d examples/sdk-palette/palette.yaml
```

`build` generates all activities in the descriptor as independent bundles and
merges them into one palette. Shared-resource definitions are parsed and shown by
`plan`, but shared-resource project generation is not implemented yet (the CLI
fails fast if `sharedResources` are present during generate/build/install).

The product design, artifact matrix and roadmap are in [`docs/SDK.md`](docs/SDK.md).

---

## What gets generated

```
build/workspace/
  <pkg>.palette.<name>.design/          palette drawer, activity type, signature,
  <pkg>.palette.<name>.model/           property section, input/output XSD
  <pkg>.palette.<name>.runtime/         EMF activity configuration model
  <pkg>.palette.<name>.{design,model,runtime}.feature/
                                       the activity implementation + SCR component

build/dist/
  palette/1.0.0/                       installable palette (design, runtime, p2 repo)
  demo/                                Studio projects + sample BW application
  DemoTools-1.0.0.zip                  shareable package
```

`palettekit build` verifies the generated workspace and palette before finishing:

- no unresolved template placeholders or `.qualifier` values
- no duplicate global XSD elements
- SCR factory PIDs match BW's ActivityManager filter
- `ActivityTypeConfigEMF` references a real ecore class/namespace
- runtime palette contains both model and runtime bundles
- `lib/bwextension.ini` and p2 features are present

---

## Install pipeline

`palettekit install` performs the same operations as TIBCO's installer for an
external palette:

1. copy the palette to `<BW_HOME>/bw/palettes/<name>/<version>/`
2. write `<BW_HOME>/bw/6.12/ext/palettes/<package>.<name>.link`
3. uninstall the previous version and p2-install the new one into the Studio
   profile (each build gets a fresh timestamp qualifier)
4. re-run BW's `setup-bwthor-launch` so Studio's runtime target and launch
   configuration include the palette's runtime bundles

---

## Verified

Done on this machine:

- [x] descriptor render, compile, jar, p2 publish
- [x] p2 install into the Business Studio profile
- [x] palette + `bw.demotools.priceorder` visible in BW design-time
- [x] Studio-created app with structured input validates with 0 errors
- [x] EAR export containing the module jar
- [x] runtime execution in Studio for the simple activity
- [x] headless engine: `Started BW Application [GraphQLDemo]` with the GraphQL activity executing (mock server `POST /graphql 200`)
- [x] multi-activity palette (Alpha inline + Beta dynamic) built, installed and both activities visible in BW design-time
- [x] runtime execution of the structured `PriceOrder` activity in Studio:
      `subtotal 325.73`, `discount 48.86`, `tax 22.84`, `shipping 25.00`,
      `total 324.71`
- [x] Input/Output Editor sections generated and the editor QName attributes
      round-trip in the model
- [x] selecting a custom root element in the Studio Editor tabs (verified)

See [`docs/DEMO.md`](docs/DEMO.md) for the demo script and the integration
gotchas this prototype encodes.

---

## Limitations / roadmap

- custom shared-resource codegen is not implemented yet (activities can declare a resource)
- multi-activity has been validated for sync activities in Studio; starter/async multi-activity builds compile but still need the Studio run matrix
- EMF is still used internally for the activity configuration model
- no hot reload yet: an embedded-engine `palettekit dev` command is the next step
- descriptor-driven property UI covers text controls; combo/checkbox/table next
- JUnit 5 test extension, contribution registry and a legacy PDK importer later

---

## Documentation

- [User guide](docs/USER_GUIDE.md)
- [CLI reference](docs/CLI.md)
- [Descriptor reference](docs/DESCRIPTOR.md)
- [Local designer UI](docs/UI.md)
- [SDK design and roadmap](docs/SDK.md)
- [SDK validation](docs/SDK-VALIDATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [BW6 lessons](docs/LESSONS.md)

---

## Layout

```
bin/palettekit                     CLI entry point
palettekit/
  descriptor.py                palette.yaml model
  schema.py                    XSD generation
  generator.py                 template renderer
  build.py                     compile / jar / p2 / install
  verify.py                    BW integration checks
  sdk_generator.py             multi-activity palette generation
  engine.py                    headless BW engine harness
  bwinstall.py                 BW/Studio path discovery
  doctor.py                    installation checks
  scaffold.py                  `palettekit init`
  plan.py                      `palettekit plan`
  cli.py                       command line interface
  templates/palette/           Eclipse project templates (from the PDK GSON sample)
  templates/variants/          runtime variants (sync/async/starter/graphql)
examples/demo-tools/           demo descriptor, sample BW app, generated output
examples/sdk-palette/          full SDK-mode descriptor (5 activity shapes)
examples/graphql-connector/    GraphQL palette descriptor
examples/graphql-query/        working GraphQL Query activity + mock server
examples/sharedresource-apiconnection/  custom shared-resource palette
extensions/junit5/             JUnit 5 design-time test extension
tests/                         unittest suite
docs/
  README.md                    documentation index
  USER_GUIDE.md                end-user guide
  DEMO.md                      team demo script
  CLI.md                       generated CLI reference
  DESCRIPTOR.md                palette.yaml reference
  SDK.md                       SDK product design and roadmap
  ENGINE.md                    headless engine requirements
  ARCHITECTURE.md              pipeline and module map
  LESSONS.md                   every BW6 gotcha and where it is handled
Makefile                       test / generate / build / install shortcuts
pyproject.toml                 package metadata and palettekit entry point
```
