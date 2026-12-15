# Property Rules

**Motive:** `visibleWhen`/`enabledWhen`/`requiredWhen` on activity
properties (not just shared-resource fields). Rules reference another
property in the same tab: `Username`/`Password` appear (with a `*` required
marker) only when `Auth Type` is `BASIC`, `Proxy Host` is editable only when
`Use Proxy` is checked, and the Advanced tracing properties follow
`Trace Enabled`.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from
the repository root.

## Validate

```bash
./bin/palettekit validate -d examples/property-rules/palette.yaml
```

## Generate and build

```bash
./bin/palettekit generate -d examples/property-rules/palette.yaml -o /tmp/property-rules
./bin/palettekit build    -d examples/property-rules/palette.yaml -o /tmp/property-rules \
  --bw-home "$BW_HOME" --no-install
```

## Look for in the generated workspace

- `...design/FetchDataGeneralSection.java`: a row composite per ruled
  General property, `updateVisibility()` called at the end of
  `initBindings()` and from the `authType`/`useProxy` listeners
- `...design/FetchDataAdvancedSection.java`: the same shape for the
  Advanced tab, ruled by `traceEnabled`
