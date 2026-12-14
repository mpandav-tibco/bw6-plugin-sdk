# Demo Tools

**Motive:** the complete single-activity story. `PriceOrder` is a synchronous
activity with nested `object`, repeating `array` and `enum` schema fields, an
optional fault schema, an activity property (Tax Rate) and a bundled BW demo
application.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/demo-tools/palette.yaml
```

Expect `VALID: DemoTools 1.0.0 (1 activities, 0 shared resources)`.

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o /tmp/demo-tools
./bin/palettekit build    -d examples/demo-tools/palette.yaml -o /tmp/demo-tools \
  --bw-home "$BW_HOME" --no-install
```

The build compiles the Eclipse projects, publishes a p2 repository and writes
`/tmp/demo-tools/dist/DemoTools-1.0.0.zip`.

## 3. Install

```bash
./bin/palettekit install -d examples/demo-tools/palette.yaml -o /tmp/demo-tools \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

1. Restart Business Studio.
2. Import `PriceOrderDemo` and `PriceOrderDemo.application` from the demo zip
   (`/tmp/demo-tools/dist/.../demo/bw-app/`). Import only these two: not
   `demo/studio-projects/`, which would add the Studio-only `design` bundle to the run.
3. Open `PriceOrderDemo/Processes/priceorderdemo/MainProcess.bwp`.

## 5. What to see and try

The **Demo Tools** drawer contains **PriceOrder**. The process wires a Timer
into it. Leave `Tax Rate (%)` at `8.25` and run the process. The Timer mapping
sends a GOLD customer, three line items, `SAVE10` and express shipping, so the
output should show subtotal `325.73`, discount `48.86`, tax `22.84`,
shipping `25.00`, total `324.71`. Change the Tax Rate property and run again to
see the tax and total move.

## 6. Look for in the generated workspace

- `...design.priceorder/PriceOrderGeneralSection.java`, `...AdvancedSection.java`
  and the input/output editor sections
- `...model/model/demotools.activity.ecore` with the typed input/output/fault model
- `...runtime/PriceOrderInput.java`, `PriceOrderOutput.java` and `PriceOrderActivityBase.java` (generated)
- `logic/PriceOrderSynchronousActivity.java` next to `palette.yaml`: the pricing code, yours to edit and never overwritten ([guide](../../docs/ACTIVITY-LOGIC.md))
- `...design/schema/PriceOrderSchema.xsd` with the enum simple type and repeating item
