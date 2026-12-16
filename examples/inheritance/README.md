# Inheritance Tools

**Motive:** share common properties, schema fields and fault definitions
across activities (and shared-resource fields across resources) without
repeating them. `BaseCall` is an abstract activity template and
`BaseConnection` an abstract shared-resource template: both are validated
but never generated. `FetchOrder` and `SubmitOrder` extend `BaseCall`;
`ApiConnection` extends `BaseConnection`.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from
the repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/inheritance/palette.yaml
```

The validate line reports how many activities and shared resources came
from inheritance (2 activities, 1 shared resource in this example).

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/inheritance/palette.yaml -o /tmp/inheritance
./bin/palettekit build    -d examples/inheritance/palette.yaml -o /tmp/inheritance \
  --bw-home "$BW_HOME" --no-install
```

## 3. Look for in the generated workspace

- bundle sets for `FetchOrder` and `SubmitOrder` (and `ApiConnection`)
  only - there is no `BaseCall` or `BaseConnection` bundle, palette entry
  or logic stub
- in each concrete activity: the inherited `endpoint` and `timeout`
  properties, `correlationId` input, `result` output and
  `errorCode`/`errorMsg` fault fields, merged with its own additions
- in `ApiConnection`: the inherited `host` and `timeout` fields, its own
  `port` default (`8443`) replacing the base default in the base position,
  and the added `apiKey` field
