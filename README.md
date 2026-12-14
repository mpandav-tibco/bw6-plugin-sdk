# PaletteKit

**Descriptor-driven SDK for TIBCO BusinessWorks 6 plugin development.**

[![CI](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/ci.yml)
[![Docs](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/docs.yml/badge.svg)](https://mpandav-tibco.github.io/bw6-plugin-sdk/)

**Documentation: <https://mpandav-tibco.github.io/bw6-plugin-sdk/>**

## What it is

Building a BW6 palette by hand means creating and wiring a dozen Eclipse
projects (design, model, runtime, features, shared resources, MANIFESTs, EMF
models, p2 metadata) before a single activity works. PaletteKit produces the
same PDK-compatible output from one YAML descriptor: you describe the palette,
and it generates the projects, compiles them, publishes a p2 repository and
installs it into Business Studio.

```yaml
palette:
  name: MyTools
  package: com.example.bw.mytools
  namespace: http://ns.example.com/bw/palette/mytools
  version: 1.0.0
activities:
  - name: Hello
    kind: sync
    input:  [{ name: name, type: string }]
    output: [{ name: greeting, type: string }]
```

## What you get

- **Palettes, activities and starters** - generated design, model and runtime bundles
- **Shared resources** - native BW controls, rules, validation and groups
- **Schemas** - input/output/fault XSDs generated from the descriptor
- **Your code stays yours** - activity logic lives in `logic/` next to
  `palette.yaml` and is never overwritten by a rebuild
- **Designer UI** - a local web editor over the same YAML, with a Studio preview
- **MCP server** - the same operations for AI clients
- **Headless engine** - run `.bwt` suites against a real BW runtime, or from JUnit 5

## Quick start

Requires Python 3.10+. `build`, `install` and the engine also need a TIBCO
BusinessWorks 6 / Business Studio installation (`BW_HOME`); authoring does not.

```bash
pip install git+https://github.com/mpandav-tibco/bw6-plugin-sdk.git

palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools
palettekit validate -d palette.yaml
palettekit build    -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install  -d palette.yaml -o build --bw-home "$BW_HOME"
```

Then restart Studio and find your palette in the drawer. The
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/) walks
through this end to end, including writing the activity logic.
`palettekit --help` lists every command (`ui`, `mcp`, `test`, `dev`, `doctor`,
`repair` and more).

## Documentation

**Using PaletteKit** is covered by the
[published site](https://mpandav-tibco.github.io/bw6-plugin-sdk/):
[concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/),
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/),
[descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/),
[examples](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/),
[CLI](https://mpandav-tibco.github.io/bw6-plugin-sdk/CLI/),
[MCP server](https://mpandav-tibco.github.io/bw6-plugin-sdk/MCP/),
[FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/) and the
[support matrix](https://mpandav-tibco.github.io/bw6-plugin-sdk/support-matrix/).

**Working on PaletteKit itself** is covered by the engineering notes in
[`docs/`](docs/README.md): architecture, SDK design and roadmap, engine
internals, validation results and BW6 lessons learned.

## Contributing

Changes go through pull requests; see [`AGENTS.md`](AGENTS.md) for the
workflow and conventions. Before opening one:

```bash
python3 -m unittest discover -s tests
npm test                                          # when frontend files changed
ruff check palettekit tests --select E9,F63,F7,F82
```

The site is built from `docs/` and `mkdocs.yml`; preview it with
`pip install -r requirements-docs.txt && mkdocs serve` (CI runs
`mkdocs build --strict` and redeploys on every push to `main`).

Platform and version coverage is in the
[support matrix](https://mpandav-tibco.github.io/bw6-plugin-sdk/support-matrix/);
verified on BW 6.12 with macOS (end to end) and Windows 11 (build/install).
