# Concepts

The vocabulary of PaletteKit, one term at a time.

The short version: you describe a **palette** in a **descriptor**; the palette
contains **activities** (including **starters**) and **shared resources**, each
with **schemas**; you **build** the palette, then **install** it into Studio,
where you use it through the **designer** or an **MCP client**.

```mermaid
flowchart LR
    D["palette.yaml<br/>descriptor"] --> G["generate<br/>Eclipse projects"]
    G --> B["build<br/>bundles + p2 repo"]
    B --> I["install<br/>BW6 + Studio"]
    I --> S["Studio<br/>palette drawer"]
    I --> E["headless engine<br/>runtime"]
    D --> U["designer UI<br/>palettekit ui"]
    D --> M["MCP server<br/>palettekit mcp"]
```

## Descriptor

`palette.yaml` is the single source of truth. It declares the palette metadata,
its activities and their properties, input/output/fault schemas, shared
resources and an optional demo application. Everything PaletteKit generates -
Eclipse projects, XSDs, Java scaffolds, the p2 repository - is derived from it.

A descriptor can be one file or several: entries can be loaded from another
file with `ref: ./activities/my-activity.yaml`. `schemaVersion: 1` is the only
supported version.

```bash
palettekit validate -d palette.yaml    # parse + check
palettekit schema                     # print the JSON Schema
```

See the [descriptor guide](DESCRIPTOR.md) for the model and the
[descriptor key reference](DESCRIPTOR-REFERENCE.md) for every key. The
[multi-file example](examples/multifile-descriptor.md) shows `ref:`
composition.

## Palette

A palette is the installable plugin Studio shows as a drawer of activities and
shared resources. One palette is one descriptor, but it can hold many
activities and shared resources. A palette ships exactly one design bundle, one
model bundle and one runtime bundle. The palette
`name` drives activity IDs (`bw.<name>.<activity>`), the `package` drives
Eclipse bundle and Java package names, and `displayName` is the drawer label.

A built palette contains design, model and runtime bundles plus design and
model feature projects and a p2 repository. The [support matrix](support-matrix.md) lists what
a palette can contain today.

## Activity

An activity is a unit of work you drag into a BusinessWorks process. It has a
kind (`sync`, `async` or `starter`), a schema mode (`inline` or `dynamic`),
optional properties rendered in the General and Advanced tabs, and
input/output/fault schemas.

Every activity gets its own Java package and palette entry in the palette's design bundle, and
its own SCR runtime component inside the palette's runtime bundle. Activities
are the `activities:` list in the descriptor; see
[Activities](DESCRIPTOR.md#activities).

## Starter

A starter is an activity with `kind: starter`. Instead of being invoked in the
middle of a process it is an event source: it starts a process instance for
each event, has no Input tab, and is generated with an `EventSource` runtime
class. Think of it as the process trigger, not a step.

The [Starter Only example](examples/starter-only.md) is the smallest starter
palette; [Multi Tools](examples/multi-tools.md) mixes activities in one
palette.

## Shared resource

A shared resource is a reusable configuration object that lives in a
BusinessWorks project - a connection, credentials, timeouts - created once and
bound to activities. In the descriptor each shared resource declares `fields`
with types, defaults and UI hints; PaletteKit generates its EMF model, Studio
design UI, runtime factory and feature projects.

Activities bind to one by name with `resource: <ResourceName>` and get a
property to select the configured instance. Fields can also reference native
BW resources (SSL Client, Identity Provider) through `resourceType` and
`resourceViewer`.

See [UI Showcase](examples/ui-showcase.md) for every field key and
[GraphQL Connector](examples/graphql-connector.md) for a realistic resource.

## Schema (input, output, fault)

Every activity has up to three schemas, generated as XSD global elements:

| Schema | Direction | Meaning |
|---|---|---|
| `input` | process -> activity | data the activity receives |
| `output` | activity -> process | data the activity returns |
| `fault` | activity -> process | error payload when the activity throws |

Fields have a type (`string`, `int`, `decimal`, `boolean`, `object`, `array`,
...), can be nested, repeating (`array` with `itemName`), enumerated or
optional - all from the descriptor. With `schema: inline` the schema is fixed in
the descriptor; with `schema: dynamic` the Input/Output Editor lets the user
pick the root element per activity instance (stored as a QName in the model).

See [Schema fields](DESCRIPTOR.md#schema-fields).

## Build vs install

| | `generate` | `build` | `install` |
|---|---|---|---|
| What it does | render Eclipse projects | generate, EMF codegen, compile, jar, publish p2, assemble the palette | copy the palette into BW6, write the link file, p2-install into Studio |
| Needs BW/Studio | no | yes (`--bw-home` supplies the JDK and p2 tooling) | yes |
| Writes | `build/workspace/` | `build/dist/` | `$BW_HOME` and the Studio p2 profile |

`build --no-install` stops after assembling `build/dist/`; `install --no-studio`
stops before the Studio p2 step. Install is not fully transactional - p2 state
is external - so `palettekit repair` exists. See
[Running and testing](running-and-testing.md#pipeline-stages).

## Designer and MCP client

Both are *clients* of the same descriptor and the same operations as the CLI -
neither is a second source of truth.

- **Designer** - `palettekit ui -d palette.yaml` opens a local browser app with
  a plugin tree, a form for every descriptor key, a live YAML pane, an
  approximate Studio preview and buttons that run validate/plan/generate/build/
  install/test. See [Designer UI](UI.md).
- **MCP client** - `palettekit mcp` serves the descriptor over the Model
  Context Protocol (stdio), so AI clients can read/write the descriptor,
  validate, preview, plan, generate, build, install and run tests. See the
  [MCP server](MCP.md).

![The designer's approximate Studio preview](assets/designer-preview-modal.png)

*The designer's Preview pane renders the descriptor's Studio layout
approximately.*

Both talk to the same parser, schema and planner, so a descriptor edited in the
designer behaves identically in the CLI, Studio and an MCP client.
