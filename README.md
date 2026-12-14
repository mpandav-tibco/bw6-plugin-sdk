# PaletteKit

**Descriptor-driven SDK for TIBCO BusinessWorks 6 plugin development.**

## Why we build it

Building a BW6 palette by hand means creating and wiring a dozen Eclipse
projects - design, model, runtime, features, shared resources, MANIFESTs,
EMF models, p2 metadata - before a single activity works. It is slow, easy to
get subtly wrong, and every connector repeats the same work.

The official PDK is the right foundation - its wizard generates and manages
the Eclipse project set (`plugin.xml`, `MANIFEST.MF`, model/design/runtime
bundles, features, p2 metadata) so you can focus on the design-time UI and the
runtime activity logic. The cost is the surrounding learning curve: you work
inside a multi-project Eclipse workspace, need Eclipse/EMF/SWT and PDE/Tycho
fluency, and every change goes through a build-install-restart-debug loop
before you see it in Studio.

PaletteKit keeps that same PDK-compatible output but lets you describe it in
one YAML descriptor, with the vocabulary in one schema and a
`generate -> build -> install` loop (or a local designer and a headless
engine) instead of navigating Eclipse projects by hand.

## What it is

You describe a palette in `palette.yaml` - activities, starters, shared
resources, schemas and design-time UI - and PaletteKit generates the complete
BW6 project set, compiles it, publishes a p2 repository and installs it into
Business Studio.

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

- **Palette, activities, starters** - generated design/model/runtime bundles
- **Shared resources** - with native BW controls (text, spinner, combo,
  key-value tables, resource references) and rules/validation/groups
- **Schemas** - input/output/fault XSDs from the descriptor
- **Designer UI** - a local web editor for the descriptor with preview
- **MCP server** - the same capabilities exposed to AI clients
- **Headless engine** - run and test the generated activity in a real BW
  runtime, or as a JUnit 5 extension
- **Your code stays yours** - custom logic lives in user-owned folders
  (e.g. `src-custom`, `logic/`) that regeneration never overwrites

## Quick start

```bash
pip install -e .

palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build    -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install  -d palette.yaml -o build --bw-home "$BW_HOME"

# visual editing
palettekit ui -d palette.yaml

# AI clients
palettekit mcp -d palette.yaml

# run the generated plugin in a headless engine
palettekit test -d palette.yaml --bw-home "$BW_HOME"
```

`palettekit doctor`, `init`, `dev`, `schema`, `repair`, `uninstall` and
`reference` round out the CLI.

## Documentation

The documentation lives in [`docs/`](docs/) and is published as a MkDocs site
(see [`mkdocs.yml`](mkdocs.yml)):

- [Concepts](docs/concepts.md)
- [Tutorial: your first activity](docs/tutorial.md)
- [Descriptor reference](docs/DESCRIPTOR.md)
- [Designer UI](docs/UI.md)
- [Running and testing](docs/running-and-testing.md)
- [MCP server](docs/MCP.md)
- [Support matrix](docs/support-matrix.md)

Engineering material (architecture, lessons, validation) is in the same
folder for contributors.

To preview the site locally (run from the repository root):

```bash
pip install -r requirements-docs.txt
mkdocs serve              # http://127.0.0.1:8000
mkdocs build --strict     # same check CI runs; fails on broken links
```

## Requirements

- **TIBCO BusinessWorks 6 / Business Studio with `BW_HOME` set** - required
  for build, install and engine runs (BW ships the JRE/JDK used to compile).
  Descriptor authoring works without BW.
- **Python 3.10+** while the CLI is distributed as a Python package
- Optional: `ruamel.yaml` (comment-preserving designer edits),
  `jsonschema` (schema enforcement in `validate`)

Platform and version support lives in the [support matrix](docs/support-matrix.md).
