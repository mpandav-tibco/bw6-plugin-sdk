# PaletteKit user guide

PaletteKit builds TIBCO BusinessWorks 6 palettes from one YAML descriptor:
Eclipse projects, activity schemas, Java scaffolds, the p2 repository, the
Studio installation and optionally a headless engine run. This guide is a
one-page overview of the workflow; each section links to the page that owns the
details. For a guided first activity start with the [Tutorial](tutorial.md).

## Requirements

- Python 3.10+ (`PyYAML` is the only runtime dependency).
- TIBCO BusinessWorks 6 and Business Studio for `build`, `install` and
  `engine`; generation and planning work without them.

The full list is under [Requirements](index.md#requirements) on the home page,
and platform/BW-version support is in the [support matrix](support-matrix.md).

## Install

Install the CLI as described on the [home page](index.md#install), then check it
with `palettekit --help`.

## First palette

```bash
palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools

# inspect the palette before generating anything
palettekit plan -d palette.yaml
```

Then run the [quick start](index.md#quick-start) loop (validate, generate,
build, install).

Your activity code lives in `logic/` next to `palette.yaml`. It is created once
and never overwritten, so rebuilding keeps your changes
([Writing activity logic](ACTIVITY-LOGIC.md)). Do not edit `build/`.

Then restart Business Studio and import the sample BW application from
`build/dist/*.zip` (`demo/bw-app/`).

## Walkthrough: validate, generate, build, install

The transcripts below are real output from running the commands against
`examples/ui-showcase` with a BusinessWorks 6.12 installation. `BW_HOME`
points at the BW installation; from a checkout without an install, run
`./bin/palettekit` instead of `palettekit`.

### Validate

```console
$ export BW_HOME=/path/to/tibco_home/bw6/6.12
$ palettekit validate -d examples/ui-showcase/palette.yaml
[palettekit] VALID: UIShowcase 1.0.0 (1 activities, 1 shared resources)
```

`validate` parses the descriptor with the same grammar `build` uses and reports
the palette name, version and node counts. Nothing is written to disk.

### Generate

```console
$ palettekit generate -d examples/ui-showcase/palette.yaml -o build --bw-home "$BW_HOME"
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] projects rendered at build/workspace
```

`generate` renders the Eclipse projects (palette, shared resource and their
model/design/runtime fragments) into `build/workspace` without compiling.

### Build

```console
$ palettekit build -d examples/ui-showcase/palette.yaml -o build --no-install --bw-home "$BW_HOME"
[palettekit] rendering UI Showcase 1.0.0
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.uishowcase.palette.uishowcase.model (cached 65f3350b4dde65c5)
[palettekit] EMF codegen com.acme.bw.uishowcase.sharedresource.showcaseclient.model (cached 0c5612b8cd8c69f1)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.model (12 files)
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.model (11 files)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.design (7 files)
Note: build/workspace/com.acme.bw.uishowcase.sharedresource.showcaseclient.design/src/com/acme/bw/uishowcase/sharedresource/showcaseclient/design/wizard/ShowcaseClientWizard.java uses or overrides a deprecated API.
Note: Recompile with -Xlint:deprecation for details.
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.design (10 files)
[palettekit] javac com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime (3 files)
Note: build/workspace/com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime/src/com/acme/bw/uishowcase/sharedresource/showcaseclient/runtime/ShowcaseClientResourceFactory.java uses unchecked or unsafe operations.
Note: Recompile with -Xlint:unchecked for details.
[palettekit] javac com.acme.bw.uishowcase.palette.uishowcase.runtime (13 files)
[palettekit] jar com.acme.bw.uishowcase.palette.uishowcase.design_1.0.0.202612141555.jar
[palettekit] jar com.acme.bw.uishowcase.palette.uishowcase.model_1.0.0.202612141555.jar
[palettekit] jar com.acme.bw.uishowcase.palette.uishowcase.model_1.0.0.202612141555.jar
[palettekit] jar com.acme.bw.uishowcase.palette.uishowcase.runtime_1.0.0.202612141555.jar
[palettekit] jar com.acme.bw.uishowcase.sharedresource.showcaseclient.design_1.0.0.jar
[palettekit] jar com.acme.bw.uishowcase.sharedresource.showcaseclient.model_1.0.0.jar
[palettekit] jar com.acme.bw.uishowcase.sharedresource.showcaseclient.model_1.0.0.jar
[palettekit] jar com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime_1.0.0.jar
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.design.feature
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.model.feature
[palettekit] feature com.acme.bw.uishowcase.palette.uishowcase.runtime.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.design.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.model.feature
[palettekit] feature com.acme.bw.uishowcase.sharedresource.showcaseclient.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [0 seconds].
[palettekit] demo archive build/dist/UIShowcase-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at build/dist/palette/1.0.0
```

`build` runs the whole chain: render, EMF codegen, `javac`, jar, p2 metadata and
palette assembly. `--no-install` keeps it from touching the BW installation;
the assembled palette and demo archive land under `build/dist/`. The `javac`
`Note:` lines are compiler advisories for generated code, not errors.

### Install

```console
$ palettekit install -d examples/ui-showcase/palette.yaml -o build --no-studio --bw-home "$BW_HOME"
[palettekit] palette copied to <BW_HOME>/bw/palettes/uishowcase/1.0.0
[palettekit] link file <BW_HOME>/bw/6.12/ext/palettes/com.acme.bw.uishowcase.uishowcase.link
[palettekit] skipped Studio p2 installation (--no-studio)
```

`install` copies the built palette into `$BW_HOME/bw/palettes/<name>/<version>`
and writes the `.link` file BW reads at startup. `--no-studio` stops before the
p2 install into Studio (useful to inspect the filesystem side); drop it to
install the design features into Business Studio as well.

## Commands

There is one command per pipeline stage plus tooling (`ui`, `mcp`, `doctor`,
`clean`, `schema`, `reference`). The [CLI reference](CLI.md) documents every
command, option and exit code; `palettekit --help` lists them too.

## Descriptor

The YAML descriptor is the single source of truth for the palette, its
activities and shared resources. Minimal example (full grammar in
[DESCRIPTOR.md](DESCRIPTOR.md)):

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

A palette can contain several activities and shared resources; each activity
becomes an independent set of bundles merged into one palette.

## Working in Business Studio

Install the palette, restart Studio and import the sample application from the
generated zip. The [tutorial](tutorial.md#7-install-it-and-see-it-in-studio)
walks through the Studio steps, and
[Palette not visible in Studio](faq.md#palette-not-visible-in-studio-after-install)
covers the common failures. Dynamic-schema activities use the **Input Editor** /
**Output Editor** tabs; a shared resource is created first and then selected in
the activity's General tab.

## Headless engine

`palettekit engine` runs a BW application without the Studio GUI, either
reusing the runtime assembly Studio already created or assembling one from the
workspace. [Running the engine directly](running-and-testing.md#running-the-engine-directly)
documents the options, the Studio launch prerequisite, logs and exit codes;
[`palettekit test`](running-and-testing.md#palettekit-test) generates and runs
the descriptor's demo suite, and the
[JUnit 5 extension](running-and-testing.md#junit-5-extension) wraps it for
tests.

## Testing

[Testing PaletteKit itself](running-and-testing.md#testing-palettekit-itself)
covers the unit tests, the designer smoke test, lint and the gated BW6 E2E
workflow; the [JUnit 5 extension](running-and-testing.md#junit-5-extension)
covers engine-backed tests. `palettekit doctor` checks an installation and
`palettekit test` runs the demo suite.

## Troubleshooting

Common authoring, build and runtime errors are in the [FAQ](faq.md). For a
partial p2/Studio state use `palettekit repair` and the
[install/repair runbook](install-repair-runbook.md).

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
- [Support matrix](support-matrix.md) - what is validated where
- [SDK.md](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/SDK.md) - architecture, activity matrix and roadmap
- [ARCHITECTURE.md](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/ARCHITECTURE.md) - how the pipeline is put together
- [LESSONS.md](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/LESSONS.md) - every BW6 gotcha we hit and how it is handled
