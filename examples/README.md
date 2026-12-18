# Examples

Runnable palettes, each covering one descriptor feature. They double as the
golden-snapshot fixtures (`tests/golden/<example>/`), the real-Studio UI test
workspaces (`tools/qa-studio-ui-macos/QUEUE.md`) and the source material for the
example pages under `docs/examples/`.

Every example has at least one of those roles. Before deleting or renaming one,
update the golden snapshot, the Studio queue/config and the docs page together.

| Example | What it shows | Golden | Studio UI | Docs |
|---|---|---|---|---|
| `starter-only` | `kind: starter` - an event-source activity with no Input tab | yes | #12 | [starter-only.md](../docs/examples/starter-only.md) |
| `demo-tools` | one complete activity: nested schemas, property, fault, demo app | yes | #3 | [demo-tools.md](../docs/examples/demo-tools.md) |
| `multi-tools` | two activities in one palette (inline + dynamic schema) | yes | #8 | [multi-tools.md](../docs/examples/multi-tools.md) |
| `inheritance` | `abstract: true` / `extends` for activities and shared resources | yes | #4 | [inheritance.md](../docs/examples/inheritance.md) |
| `graphql-connector` | a full connector: one SR, four activities, logic in plain Java | yes | #6 | [graphql-connector.md](../docs/examples/graphql-connector.md) |
| `ui-showcase` | every shared-resource field key and activity control | yes | #16, #17 | [ui-showcase.md](../docs/examples/ui-showcase.md) |
| `multifile-descriptor` | `ref:` to shared-resource fragments across files | - | #9 | [multifile-descriptor.md](../docs/examples/multifile-descriptor.md) |
| `schema-import` | `inputSchema`/`outputSchema`/`faultSchema` from XSD and WSDL | yes | #10 | [schema-import.md](../docs/examples/schema-import.md) |
| `dynamic-schema` | `schema: dynamic` with Input/Output Editor tabs | yes | #11 | [dynamic-schema.md](../docs/examples/dynamic-schema.md) |
| `async-activity` | `kind: async` - returns immediately, resumes via callback | yes | #13 | [async-activity.md](../docs/examples/async-activity.md) |
| `signalin-activity` | `kind: signalin` - Signal-In waits inside a running process | yes | #14 | [signalin-activity.md](../docs/examples/signalin-activity.md) |
| `property-rules` | `visibleWhen` / `enabledWhen` / `requiredWhen` | - | #1 | [property-rules.md](../docs/examples/property-rules.md) |
| `custom-tab` | `customTabs` with a user-owned section class | yes | #2 | [custom-tab.md](../docs/examples/custom-tab.md) |
| `multi-sr-demo` | several shared resources in one palette | yes | #5 | [multi-sr-demo.md](../docs/examples/multi-sr-demo.md) |
| `sdk-palette` | toolbar/palette entry points and module-property markers | yes | #7 | [sdk-palette.md](../docs/examples/sdk-palette.md) |
| `sr-packs` | reusable shared-resource fragments (`ref:` building blocks, not a palette) | - | #15 (via fixture) | [sr-packs.md](../docs/examples/sr-packs.md) |
| `sharedresource-apiconnection` | a hand-written BW6 shared-resource palette driven by `build.py` | - | - | [sharedresource-apiconnection.md](../docs/examples/sharedresource-apiconnection.md) |

Run one example from its directory:

```bash
cd examples/starter-only
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

`build/` output is git-ignored. Never commit generated workspaces or dist
archives from this directory.
