# PaletteKit user guide

PaletteKit builds TIBCO BusinessWorks 6 palettes from one YAML descriptor:
Eclipse projects, activity schemas, Java scaffolds, the p2 repository and the
Studio installation.

## Requirements

- macOS or Linux
- Python 3.10+ (`PyYAML` is the only runtime dependency)
- TIBCO BusinessWorks 6 and Business Studio for `build`/`install`/`engine`
  (generation and planning work without them)

## Install

From the repository:

```bash
pip install -e .
# or run it without installing
./bin/palettekit --help
```

## First palette

```bash
palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools

palettekit plan  -d palette.yaml
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

Then restart Business Studio and import the sample BW application from
`build/dist/*.zip` (`demo/bw-app/`).

## Commands

| Command | Purpose |
|---|---|
| `palettekit init` | create a starter `palette.yaml` |
| `palettekit plan` | show what the descriptor would generate |
| `palettekit generate` | render the Eclipse projects only |
| `palettekit build` | generate, compile, jar, publish p2, assemble the zip |
| `palettekit install` | copy the palette into BW6 and install into Studio |
| `palettekit uninstall` | remove the palette from Studio |
| `palettekit dev` | rebuild/reinstall when files change |
| `palettekit engine` | run a BW application in a local headless engine |
| `palettekit doctor` | check the BW/Studio installation and palette links |
| `palettekit clean` | remove build output |

`build` and `install` need `--bw-home` (or `BW_HOME`).

## Descriptor

The full grammar is in [`DESCRIPTOR.md`](DESCRIPTOR.md). Minimal example:

```yaml
palette:
  name: MyTools
  displayName: My Tools
  package: com.acme.bw.mytools
  namespace: http://ns.acme.com/bw/palette/mytools
  version: 1.0.0
  provider: ACME Corp

activities:
  - name: Hello
    kind: sync          # starter | sync | async
    schema: inline      # inline | dynamic
    property: { name: greeting, label: Greeting, default: Hello }
    input:
      - { name: name, type: string }
    output:
      - { name: message, type: string }
```

A palette can contain several activities; each becomes an independent set of
bundles merged into one palette.

## Working in Business Studio

1. `palettekit install ...`
2. Restart Business Studio.
3. Import the sample application from the generated zip.
4. Drag the activity from the palette drawer into a process.
5. Run or debug the process.

For dynamic-schema activities, use the **Input Editor** / **Output Editor**
tabs to select or create the root element. For activities with a shared
resource, create the resource first and select it in the activity's General tab.

## Headless engine

`palettekit engine` can reuse the runtime assembly Business Studio already
created, instead of assembling Equinox itself:

1. In Studio, create and run a **BW Application** launch configuration once
   for your workspace. Studio writes
   `.com.tibco.bw.rad/BWApplication.launch` and
   `.metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini`.
2. Then run:

```bash
palettekit engine --bw-home "$BW_HOME" \
  --workspace /path/to/studio-workspace --studio-launch \
  [--timeout 240] [--keep]
```

`--keep` leaves the engine running; otherwise it stops after the application
starts or the timeout expires. The engine log is written to
`.../org.eclipse.pde.core/BWApplication/engine.log`.

Without `--studio-launch`, the command builds its own configuration from
`runtime.target` (this mode is still being hardened).

## Testing

- `make test` - unit tests for descriptor, schema, generator, SDK generator and
  engine configuration
- `palettekit doctor` - installation sanity check
- `extensions/junit5` - JUnit 5 design-time tests (`bwdesign` import + validate)
- `palettekit engine` - headless BW engine (in progress)

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Palette not in Studio | design feature not installed | `palettekit install` and restart Studio |
| Activity missing at runtime | `lib/bwextension.ini` missing | reinstall; `palettekit doctor` checks it |
| `No ComponentFactory found` | SCR factory PID not `com.tibco.bw.palette.*` | keep the TIBCO prefix in the factory PID |
| Launch config misses bundles | Studio runtime target is stale | `palettekit install` refreshes it |
| Old code still runs | p2 keys by version | rebuild (new qualifier) and reinstall |
| `Duplicate definition of element` | duplicate XSD element | the schema generator emits one definition; check custom XSD edits |
| `prefix cannot be "null"` | genxdm element built with a null prefix | pass `""` for unqualified elements |
| Input mapping type errors | literal text for typed XSD elements | use `xs:int()`, `xs:decimal()`, `xs:boolean()` |
| `eAttributes is null` | process saved against an older model | delete and re-import a fresh sample app |
| Engine WSDL NPE | headless engine bundle wiring | see `SDK.md`; engine is still in progress |

## Where things land

```
<TIBCO_HOME>/bw/palettes/<name>/<version>/   palette (design, runtime, p2 repo)
<TIBCO_HOME>/bw/<version>/ext/palettes/      palette link files
<TIBCO_HOME>/studio/...                     Studio p2 profile (design bundles)
```

## Getting help

Run `palettekit <command> --help`, or read:

- [`DESCRIPTOR.md`](DESCRIPTOR.md) - descriptor reference
- [`SDK.md`](SDK.md) - architecture, activity matrix and roadmap
- [`ARCHITECTURE.md`](ARCHITECTURE.md) - how the pipeline is put together
- [`LESSONS.md`](LESSONS.md) - every BW6 gotcha we hit and how it is handled
