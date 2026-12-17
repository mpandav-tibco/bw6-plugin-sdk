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
    Windows 11 is verified with BW 6.12 HF05 (CLI, Studio and a real local
    AppNode) and with BW 6.13 for the headless engine; macOS is not verified
    (see the [support matrix](support-matrix.md#platforms)). Examples use bash syntax;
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

You write two things; PaletteKit turns them into a palette that Studio and the
BW engine already know how to use.

```mermaid
flowchart LR
    Y["<b>palette.yaml</b><br/>what the activity looks like:<br/>fields, schemas, tabs"]
    L["<b>logic/*.java</b><br/>what the activity does"]
    P["<b>palettekit</b><br/>build + install"]
    S["<b>Business Studio</b><br/>palette drawer, General /<br/>Input / Output tabs"]
    E["<b>BW engine</b><br/>runs your activity<br/>inside a process"]
    Y --> P
    L --> P
    P --> S
    P --> E
```

`palettekit build` generates the usual BW plugin projects from the descriptor,
compiles them (together with your `logic/` code) and packages one installable
palette; `palettekit install` puts it into BusinessWorks and Studio. You never
edit the generated projects.

| Generated bundle | Used by | What it gives you |
|---|---|---|
| **design** | Business Studio | the palette drawer entry, the General/Advanced/Input/Output tabs, shared-resource editors and wizards |
| **model** | Studio and the engine | the activity's configuration model and the input/output/fault XSDs you map against |
| **runtime** | BW engine | the activity implementation (for `sync` activities it calls your `logic/` code) |

The descriptor is the single source of truth. The designer UI, the CLI and an
MCP server are all clients of the same operations, and the YAML stays
first-class and round-trippable. [Concepts](concepts.md) explains each term and
the [tutorial](tutorial.md) builds one end to end.

## Requirements

- **TIBCO BusinessWorks 6 / Business Studio with `BW_HOME` set** - the
  prerequisite the whole tool is built around: `build`, `install` and
  `engine` use the installed BW toolchain (including its bundled JRE). The
  descriptor tooling (`validate`, `plan`, `generate`, `ui`, `mcp`, `schema`)
  works without BW.
- **Python 3.10+** - only while the CLI is distributed as a Python package;
  a standalone binary would bundle it.
- Optional: `ruamel.yaml` for comment-preserving designer edits.
  `jsonschema` for schema enforcement in `palettekit validate` is a required
  dependency and ships with the install.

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
