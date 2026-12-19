# PaletteKit

**Descriptor-driven SDK for TIBCO BusinessWorks 6 plugin development.**

[![CI](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/ci.yml/badge.svg)](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/ci.yml)
[![Docs](https://github.com/mpandav-tibco/bw6-plugin-sdk/actions/workflows/docs.yml/badge.svg)](https://mpandav-tibco.github.io/bw6-plugin-sdk/)

**Documentation: <https://mpandav-tibco.github.io/bw6-plugin-sdk/>**

PaletteKit turns one YAML descriptor into a complete, PDK-compatible BW6
palette - design, model and runtime projects, features, shared resources and a
p2 repository - then installs it into Business Studio.

```yaml
palette:
  name: MyTools
  package: com.example.bw.mytools
activities:
  - name: Hello
    kind: sync
    input:  [{ name: name, type: string }]
    output: [{ name: greeting, type: string }]
```

## What you get

- **Palettes, activities and starters** - generated design, model and runtime bundles
- **Shared resources and schemas** - native BW controls, rules and groups; generated XSDs
- **Your code stays yours** - `logic/` is never overwritten by a rebuild
- **Designer UI and MCP server** - edit the same YAML in a local web editor with a Studio preview, or from AI clients (13 tools: descriptor read/write, validate, plan, preview, schema, generate, build, install, test, files)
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
through it end to end; `palettekit --help` lists every command.

## Documentation

The [published site](https://mpandav-tibco.github.io/bw6-plugin-sdk/) covers
everything: concepts, the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/), the
[descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/),
examples, the CLI, the MCP server, the FAQ and the
[support matrix](https://mpandav-tibco.github.io/bw6-plugin-sdk/support-matrix/) -
supported platforms, BW versions and what is verified where.

Working on PaletteKit itself? The engineering notes are in
[`docs/`](docs/README.md): architecture, SDK design and roadmap, engine
internals, validation results and BW6 lessons learned.

## Contributing

Changes go through pull requests; see [`AGENTS.md`](AGENTS.md). Before opening one:

```bash
python3 -m unittest discover -s tests
npm test                       # when frontend files changed
ruff check palettekit tests
mypy palettekit
```

The site is built from `docs/` and `mkdocs.yml`; preview it with
`pip install -r requirements-docs.txt && mkdocs serve`. The docs workflow
builds (`mkdocs build --strict`) on every push and pull request and deploys to
GitHub Pages only on `main`, when the repository variable `DOCS_DEPLOY` is
`true`.
