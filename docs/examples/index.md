# Examples

Runnable palettes and reusable building blocks, from a single starter activity
to a full connector. The six pages below are short guided tours; the remaining
examples are collected in the [gallery](#gallery), and every example has a full
walkthrough in its GitHub folder. Most pages show the palette as it renders in
real Studio.

![The Palette drawer in Business Studio: installed example palettes, one expanded to its activities](../assets/palette-drawer.png)

*Installed example palettes in the Studio Palette drawer; expanding one reveals its activities.*

## Start here

| Example | What it shows | Level |
|---|---|---|
| [Starter Only](starter-only.md) | The smallest palette: one starter (event source) activity | Beginner |
| [Demo Tools](demo-tools.md) | A complete single activity: nested schemas, a property, a fault and a demo app | Beginner |
| [Multi Tools](multi-tools.md) | Two activities in one palette - one inline schema, one dynamic | Intermediate |
| [Inheritance](inheritance.md) | Share properties and faults with abstract templates and `extends` | Intermediate |
| [GraphQL Connector](graphql-connector.md) | A full connector: one resource, four activities, logic in plain Java | Advanced |
| [UI Showcase](ui-showcase.md) | Every shared-resource field key in one descriptor | Advanced |

## Run any example

From the repository root (`$BW_HOME` is your BusinessWorks installation):

```bash
cd examples/<name>
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME" --no-install
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

`validate` and `generate` work without a BW installation. `build` compiles the
generated projects, publishes the p2 repository and assembles the palette in
`build/dist/`; `--no-install` keeps it from touching BW6, and `install` copies
the palette into BW6 and p2-installs the design bundles into Studio. Drop
`--no-install` to install in one step. Two entries are not palettes: `sr-packs`
is a set of fragments to `ref:` from a descriptor, and
`sharedresource-apiconnection` is built by hand with its own `build.py`.

## Gallery

Each entry links to the full walkthrough in its GitHub folder.

- **Multi-file Descriptor** - splits a descriptor across files with `ref:` and
  shared-resource fragments.
  ![CallApi in real Studio.](../assets/example-multifile-descriptor.png) ![The HTTPConnection fragment in real Studio.](../assets/example-multifile-descriptor-sr-editor.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/multifile-descriptor)

- **Dynamic Schema** - an activity whose input/output is chosen in the
  Input/Output Editor.
  ![RouteMessage in real Studio.](../assets/example-dynamic-schema.png) ![The Input Editor tab with the schema picker.](../assets/example-dynamic-schema-input-editor.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/dynamic-schema)

- **Property Rules** - conditional visibility and validation of activity
  properties.
  ![FetchData after toggling the conditional rules.](../assets/example-property-rules.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/property-rules)

- **Schema Import** - reuses an XSD/WSDL contract for schemas instead of
  typing the fields in `palette.yaml`.
  [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/schema-import)

- **Custom Tab** - a user-owned custom tab section on an activity.
  ![The hand-written Diagnostics tab in real Studio.](../assets/example-custom-tab.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/custom-tab)

- **Async Activity** - starts work, returns immediately and resumes the
  process through the BW async callback (`controller.setDone` / `postExecute`).
  ![SubmitJob in real Studio.](../assets/example-async-activity.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/async-activity)

- **Signal-In Activity** - receives signals from a running process, which
  then continues with the signal's data.
  ![SignalReceived in real Studio.](../assets/example-signalin-activity.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/signalin-activity)

- **SDK Palette** - five activity shapes across three kinds (starter, sync and
  async), inline and dynamic, plus a shared resource.
  ![ReceiveEvent in real Studio.](../assets/example-sdk-palette.png) ![The shared ApiConnection resource in real Studio.](../assets/example-sdk-palette-sr-editor.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/sdk-palette)

- **Multi Shared Resource Demo** - two shared resources in one palette, bound
  to a sender and a starter.
  ![SendMessage in real Studio.](../assets/example-multi-sr-demo.png) ![The ListenerConnection shared-resource editor in real Studio.](../assets/example-multi-sr-demo-sr-editor.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/multi-sr-demo)

- **API Connection Shared Resource** - a hand-written BW6 shared-resource
  plug-in driven by its own `build.py`.
  [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/sharedresource-apiconnection)

- **SR Template Packs** - reusable shared-resource fragments, each written for
  `sharedResources:`, that other palettes pull in with `ref:`.
  ![The KafkaConnection fragment in real Studio.](../assets/example-sr-packs-editor.png) [Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/sr-packs)
