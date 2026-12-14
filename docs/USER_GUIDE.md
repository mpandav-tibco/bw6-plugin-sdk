# PaletteKit user guide

PaletteKit builds TIBCO BusinessWorks 6 palettes from one YAML descriptor: Eclipse projects, activity schemas, Java scaffolds, the p2 repository, the Studio installation and optionally a headless engine run. This guide covers the normal workflow; the full descriptor vocabulary is in [DESCRIPTOR.md](DESCRIPTOR.md).

## Requirements

- macOS or Linux (macOS aarch64 is the validated environment)
- Python 3.10+ (`PyYAML` is the only runtime dependency)
- TIBCO BusinessWorks 6 and Business Studio for `build`/`install`/`engine` (generation and planning work without them)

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

palettekit plan    -d palette.yaml
palettekit build   -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

Your activity code lives in `logic/` next to `palette.yaml`. It is created once and never overwritten, so rebuilding keeps your changes ([Writing activity logic](ACTIVITY-LOGIC.md)). Do not edit `build/`.

Then restart Business Studio and import the sample BW application from `build/dist/*.zip` (`demo/bw-app/`).

## Commands

| Command | Purpose |
|---|---|
| `init` | create a starter `palette.yaml` |
| `validate` | check a descriptor without generating |
| `plan` | show what the descriptor would generate |
| `generate` | render the Eclipse projects only |
| `build` | generate, compile, jar, publish p2, assemble the zip |
| `install` | copy the palette into BW6 and install into Studio |
| `uninstall` | remove the palette from Studio (optionally purge files) |
| `repair` | reconcile palette files/link with the Studio p2 profile |
| `dev` | rebuild/reinstall when files change |
| `engine` | run a BW application in a local headless engine |
| `test` | run the descriptor's demo `.bwt` tests through the engine |
| `ui` | open the browser-based descriptor designer |
| `doctor` | check the BW/Studio installation and palette links |
| `clean` | remove build output |
| `schema` | print the descriptor JSON Schema |
| `reference` | print the generated CLI reference |

`build`, `install`, `uninstall`, `repair`, `dev`, `engine` and `doctor` require `--bw-home` (or `BW_HOME`); `test` prints Maven/Studio instructions instead when no BW installation is given. `-d/--descriptor` and `-o/--out` are common to the pipeline commands.

## Descriptor

Minimal example (full grammar in [DESCRIPTOR.md](DESCRIPTOR.md)):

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

A palette can contain several activities and shared resources; each activity becomes an independent set of bundles merged into one palette.

## Working in Business Studio

1. `palettekit install ...`
2. Restart Business Studio.
3. Import the sample application from the generated zip.
4. Drag the activity from the palette drawer into a process.
5. Run or debug the process.

For dynamic-schema activities, use the **Input Editor** / **Output Editor** tabs to select or create the root element. For activities with a shared resource, create the resource first and select it in the activity's General tab.

## Headless engine

`palettekit engine` runs a BW application without the Studio GUI. It can either reuse the runtime assembly Studio already created or assemble one from the workspace target platform:

1. In Studio, create and run a **BW Application** launch configuration once for your workspace (only needed for Studio mode). Studio writes `.com.tibco.bw.rad/BWApplication.launch` and `.metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini`.
2. Then run:

```bash
palettekit engine --bw-home "$BW_HOME" \
  --workspace /path/to/studio-workspace --studio-launch \
  [--app /path/to/module --app /path/to/application] \
  [--timeout 240] [--keep]
```

Without `--studio-launch`, the command assembles its own configuration from the BW installation's bundle pool and the workspace projects. `--app` substitutes specific BW projects; `--osgi-command`, `--suite-xml` and `--report-out` drive the running engine (see [ENGINE.md](ENGINE.md)).

`--keep` leaves the engine running; otherwise it stops after the application starts or the timeout expires. The engine log is `<config-dir>/engine.log`; pass `--config-dir` or `--keep-config` to keep it.

`palettekit test -d palette.yaml -o build --bw-home "$BW_HOME" --workspace <ws>` finds the demo application under `demo.appDir`, generates a suite from its `.bwt` tests and runs it through the engine. Without a BW installation it prints Maven/Studio instructions instead.

## Testing

- `make test` - unit tests for descriptor, schema, generator, SDK/shared-resource generator, install and engine configuration
- `palettekit doctor` - installation sanity check
- `palettekit test` - engine-backed `.bwt` suite for the descriptor's demo application
- `extensions/junit5` - JUnit 5 extension that starts/stops the engine around a test class
- `npm test` - DOM smoke test of the designer UI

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
| Install or repair fails | partial p2 state | run `palettekit repair`; see [install-repair-runbook.md](install-repair-runbook.md) |
| Engine does not start | stale Studio launch config or port in use | rerun the Studio launch, or pass another `--port` |

## Build time

A cold build of the multi-activity example takes about 2 minutes (it took about 7
before the classpath narrowing); a warm one about 50 seconds. A build with unchanged
inputs is served from the cache.

- javac gets a classpath narrowed to the bundles each project imports, instead of
  the roughly 3,300 jars in the BW install. When javac reports a missing package,
  the classpath is widened and retried; what was learned is remembered in
  `~/.cache/palettekit/learned-classpath-*.json`. If narrowing does not converge, the
  build falls back to the full classpath. Output is byte-identical either way.
  Set `PALETTEKIT_FULL_CLASSPATH=1` to skip narrowing.
- The package index of the install is cached in `~/.cache/palettekit/pkgindex-*.json`
  and rebuilt when the install changes.
- EMF code generation runs on a private Eclipse configuration area, so it writes no
  log files into the Studio install. `--jobs N` runs projects in parallel.

## Where things land

```
<TIBCO_HOME>/bw/palettes/<name>/<version>/   palette (design, runtime, p2 repo)
<TIBCO_HOME>/bw/<version>/ext/palettes/      palette link files
<TIBCO_HOME>/studio/...                     Studio p2 profile (design bundles)
```

## Getting help

Run `palettekit <command> --help`, or read:

- [CLI reference](CLI.md) - every command and option
- [DESCRIPTOR.md](DESCRIPTOR.md) - descriptor reference
- [SDK.md](SDK.md) - architecture, activity matrix and roadmap
- [ARCHITECTURE.md](ARCHITECTURE.md) - how the pipeline is put together
- [LESSONS.md](LESSONS.md) - every BW6 gotcha we hit and how it is handled
