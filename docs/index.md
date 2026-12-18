# PaletteKit

**Build TIBCO BusinessWorks 6 palettes from a YAML descriptor.**

Describe your palette once in `palette.yaml` - activities, starters, shared
resources, schemas and Studio UI - and PaletteKit generates the complete
Eclipse/BW6 project set: design, model and runtime bundles, feature projects
and an installable p2 repository. No Eclipse plugin project is written by hand.

## Install

PaletteKit is a command-line tool. It is not on PyPI yet, so install it from
the repository (Python 3.10+):

```bash
pip install git+https://github.com/mpandav-tibco/bw6-plugin-sdk.git
```

Or from a local checkout:

```bash
git clone https://github.com/mpandav-tibco/bw6-plugin-sdk.git
cd bw6-plugin-sdk
pip install -e .
palettekit --help
```

!!! tip "Run without installing"
    From a checkout, use `./bin/palettekit` on macOS/Linux or
    `python bin/palettekit` on Windows. The rest of this site uses
    `palettekit`; substitute that command.

!!! note "Windows"
    Windows 11 is verified with BW 6.12 HF05 (CLI, Studio and a real local
    AppNode) and with BW 6.13 for the headless engine; macOS is not verified
    (see the [support matrix](support-matrix.md#platforms)). Examples use bash syntax;
    set `BW_HOME` with `$env:BW_HOME = "C:\tibco\bw6\6.12"` in PowerShell or
    `set BW_HOME=C:\tibco\bw6\6.12` in cmd. Put multi-line commands on one
    line.

## Quick start

```bash
palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

Until `build` and `install` (which need BusinessWorks), the first commands print:

```console
--8<-- "docs/snippets/quickstart.txt"
```

`BW_HOME` is the TIBCO home containing `bw/<version>` and `studio/`.
`palettekit doctor --bw-home "$BW_HOME"` checks it.

Prefer a visual editor? Run `palettekit ui -d palette.yaml` to edit the same
YAML with a form, live YAML pane and an approximate Studio preview.

## Requirements

Python 3.10+; TIBCO BusinessWorks 6 and Business Studio for `build`, `install`
and the engine; a JDK. Generation and validation work without BW. See the
[support matrix](support-matrix.md) for platforms and verified versions, and
the [Windows notes](faq.md#windows-path-issues) for PowerShell/cmd syntax.

## Learn more

- [Tutorial](tutorial.md) - build your first activity in 10 minutes
- [Concepts](concepts.md) - descriptor, palette, activity, starter, shared resource
- [Examples](examples/index.md) - runnable palettes, from one starter to a full connector
- [Descriptor guide](DESCRIPTOR.md) - the YAML model and its keys
- [Writing activity logic](ACTIVITY-LOGIC.md) - the Java boundary
- [CLI reference](CLI.md) - every command and option
- [MCP server](MCP.md) - drive the same operations from an AI client
- [Troubleshooting](faq.md) - common errors and repairs
- [Support matrix](support-matrix.md) - what is verified where

Stuck? Run `palettekit doctor --bw-home "$BW_HOME"`, then open an issue at
[github.com/mpandav-tibco/bw6-plugin-sdk/issues](https://github.com/mpandav-tibco/bw6-plugin-sdk/issues)
with the command, descriptor excerpt and full error output.
