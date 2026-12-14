# SDK Palette

**Motive:** the "every activity shape" descriptor. One palette contains a
starter (`ReceiveEvent`), inline and dynamic sync activities
(`TransformOrder`, `LookupCustomer`), inline and dynamic async activities
(`SendRequest`, `InvokeAsync`) and one shared resource (`ApiConnection`) that
most of them bind to.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/sdk-palette/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/sdk-palette/palette.yaml -o /tmp/sdk-palette
./bin/palettekit build    -d examples/sdk-palette/palette.yaml -o /tmp/sdk-palette \
  --bw-home "$BW_HOME" --no-install
```

`generate` alone is enough to inspect the workspace; `build` proves it compiles.

## 3. Install

```bash
./bin/palettekit install -d examples/sdk-palette/palette.yaml -o /tmp/sdk-palette \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application and an **API Connection** shared
resource, then expand the **ACME Connect** drawer.

## 5. What to see and try

`ReceiveEvent` is a starter (no input tab), `TransformOrder` and
`LookupCustomer` are sync, `SendRequest` and `InvokeAsync` are async.
`LookupCustomer` and `InvokeAsync` have Input/Output Editor tabs because their
schema is dynamic; the other three show the schema declared in the descriptor.
Open the shared resource and notice `baseUrl`, `apiKey` and the optional
`timeout` fields.

## 6. Look for in the generated workspace

- 30 Eclipse projects (6 per activity) plus 6 for the shared resource
- `ReceiveEventEventSource.java`, `TransformOrderSynchronousActivity.java`,
  `LookupCustomerSynchronousActivity.java`, `SendRequestAsynchronousActivity.java`
  and `InvokeAsyncAsynchronousActivity.java`
- `...lookupcustomer/LookupCustomerInputEditorSection.java` and
  `LookupCustomerSchemaEditorTree.java` (dynamic schema only)
