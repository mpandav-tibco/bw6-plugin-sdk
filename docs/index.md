# PaletteKit

**Build TIBCO BusinessWorks 6 palettes from a YAML descriptor.**

PaletteKit is a descriptor-driven SDK for BW6 plugin development. You describe
your palette - activities, starters, shared resources, their configuration
schemas and design-time UI - in a `palette.yaml`, and PaletteKit generates the
complete Eclipse/BW6 project set: design, model and runtime bundles, shared
resources, feature projects and the installable p2 repository.

No Eclipse plugin project has to be written by hand.

## What you can build

- **Activities** - synchronous, asynchronous or process starters
- **Shared resources** - with the native BW design controls (text, password,
  spinner, checkbox, combo, key-value tables, resource references)
- **Design-time UI** - sections, tabs, conditional visibility/enablement,
  validation, collapsible groups, table columns, all from the descriptor
- **Input/output/fault schemas** - generated XSDs with nested and repeating
  elements, enums and optional fields

## Install

PaletteKit is a command-line tool. It is not on PyPI yet, so install it
straight from the repository (Python 3.10+):

```bash
pip install git+https://github.com/mpandav-tibco/bw6-plugin-sdk.git
```

Or from a local checkout:

```bash
git clone https://github.com/mpandav-tibco/bw6-plugin-sdk.git
cd bw6-plugin-sdk
pip install -e .
```

Then check the installation:

```bash
palettekit --help
```

!!! tip "Without installing"
    From a checkout you can run the tool in place: `./bin/palettekit` on
    macOS/Linux, or `python bin/palettekit` on Windows. Every command in this
    site works the same way; replace `palettekit` with that.

!!! note "Windows"
    Everything except the headless engine is verified on Windows 11 (see the
    [support matrix](support-matrix.md#platforms)). Examples use bash syntax;
    set `BW_HOME` with `$env:BW_HOME = "C:\tibco\bw6\6.12"` in PowerShell or
    `set BW_HOME=C:\tibco\bw6\6.12` in cmd. Put multi-line commands on one
    line, or continue them with a backtick (PowerShell) or `^` (cmd) instead
    of `\`.

## Quick start

```bash
# validate the descriptor
palettekit validate -d palette.yaml

# generate the Eclipse projects
palettekit generate -d palette.yaml -o build

# build and install into Studio
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

Prefer a visual editor? Open the local designer:

```bash
palettekit ui -d palette.yaml
```

It edits the same YAML - with a plugin tree, a form for every descriptor key,
a live YAML editor and an approximate Studio preview - and never saves an
invalid descriptor.

Once your first palette is installed, the
[what success looks like](tutorial.md#what-success-looks-like) checklist is the
quickest way to tell that the whole loop works.

## How it works

```mermaid
flowchart TD
    A["palette.yaml<br/>packages, activities, shared resources"] --> B["plan<br/>validated model"]
    B --> C
    subgraph C["Eclipse projects"]
        direction LR
        C1["activity.design<br/>sections, editors, wizard"]
        C2["activity.model<br/>EMF model, validator, helper"]
        C3["activity.runtime<br/>activity logic, event source"]
    end
    C --> D["EMF model<br/>generated Java"]
    D --> E["bundles<br/>compiled jars"]
    E --> F["p2 repository<br/>installable palette"]
    F --> G["Studio install<br/>palette in the drawer"]
    G --> H["designer UI / MCP client / CLI<br/>all clients of the same operations"]
```

The descriptor is the single source of truth. The designer UI, the CLI and an
MCP server are all clients of the same operations - YAML remains first-class
and round-trippable.

## Requirements

- **TIBCO BusinessWorks 6 / Business Studio with `BW_HOME` set** - the
  prerequisite the whole tool is built around: `build`, `install` and
  `engine` use the installed BW toolchain (including its bundled JRE). The
  descriptor tooling (`validate`, `plan`, `generate`, `ui`, `mcp`, `schema`)
  works without BW.
- **Python 3.10+** - only while the CLI is distributed as a Python package;
  a standalone binary would bundle it.
- Optional: `ruamel.yaml` for comment-preserving designer edits,
  `jsonschema` for schema enforcement in `palettekit validate`.

Platform and version support (macOS, Windows, Linux, engine coverage) lives
in the [support matrix](support-matrix.md).

## Where to go next

New here? Follow the learning path:

1. [Concepts](concepts.md) - palette, activity, starter, shared resource,
   schema, descriptor, build vs install, designer and MCP client
2. [Tutorial](tutorial.md) - your first activity in 10 minutes, from an empty
   directory to Studio
3. [User guide](USER_GUIDE.md) - the complete workflow reference, from install
   to Studio

Then use the reference pages:

- [Descriptor reference](DESCRIPTOR.md) - every supported key
- [Designer UI](UI.md) - screenshots and editing rules
- [Examples](examples/index.md) - every example palette, included from its README
- [Running and testing](running-and-testing.md) - pipeline stages, `palettekit test`, the engine and JUnit 5
- [CLI reference](CLI.md) - all commands
- [FAQ](faq.md) - common authoring errors and fixes
- [Support matrix](support-matrix.md) - what is validated where
- [Troubleshooting](install-repair-runbook.md) - repairing a partial install

## Next steps / getting help

Once your palette is installed, the usual next steps are: add a shared
resource or a second activity, try the [designer](UI.md) preview, and run the
demo suite with [Running and testing](running-and-testing.md).

If something does not work, check the [FAQ](faq.md) first, then run
`palettekit doctor --bw-home "$BW_HOME"`. Report bugs and ask questions at
[github.com/mpandav-tibco/bw6-plugin-sdk/issues](https://github.com/mpandav-tibco/bw6-plugin-sdk/issues) -
include the command, the descriptor excerpt, the full error output and your
BW/Studio versions.
