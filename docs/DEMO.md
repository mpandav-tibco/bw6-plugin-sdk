# BW6 extension SDK prototype - team demo

## The pitch

Today a BW6 custom plugin means: install the PDK into Studio, run a wizard, generate six Eclipse bundles, manage a target platform, launch a child Studio, import design/model there, import runtime/model again, and only then test.

The prototype turns that into:

```bash
palettekit build   -d palette.yaml --bw-home "$BW_HOME"
palettekit install -d palette.yaml --bw-home "$BW_HOME"
```

One descriptor, one command, one installable palette.

## What to show

### 1. The descriptor (`examples/demo-tools/palette.yaml`)

Everything that used to be spread across `plugin.xml`, `MANIFEST.MF`, `feature.xml`, ecore/genmodel and three Java projects is declared once. The vocabulary is in [DESCRIPTOR.md](DESCRIPTOR.md).

### 2. Generation

```bash
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o examples/demo-tools/build
```

Point out the generated projects: design/model/runtime plugins and features, all named, wired and versioned consistently.

### 3. Build

```bash
./bin/palettekit build -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build --bw-home "$BW_HOME" --no-install
```

Highlight:

- compilation happens against the JDK and bundles already in BW6
- the p2 repository is produced by Eclipse's own publisher (same as TIBCO's installer), not a custom format
- `dist/DemoTools-1.0.0.zip` contains the palette, the p2 repo and the sample application

### 4. Install

```bash
./bin/palettekit install -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build --bw-home "$BW_HOME"
```

This is the same p2 director operation the TIBCO installer performs for an external palette (`install-ext-palette-design` in `bwpostinstall.xml`).

### 5. Studio

1. Restart Business Studio.
2. Import `PriceOrderDemo` and `PriceOrderDemo.application` from the demo zip (`demo/bw-app/`).
3. Open `PriceOrderDemo/Processes/priceorderdemo/MainProcess.bwp`.
4. The **Demo Tools** drawer contains the **PriceOrder** activity.
5. Leave `Tax Rate (%)` at `8.25`, run/debug the process.
6. The Timer input mapping builds a structured order: a `customer` with segment `GOLD`, three repeating `item` elements, a `SAVE10` discount code and express shipping.
7. Expected output:

| Field | Value |
|---|---|
| `subtotal` | `325.73` |
| `discount` | `48.86` (10% code + 5% GOLD) |
| `tax` | `22.84` (8.25%) |
| `shipping` | `25.00` (express) |
| `total` | `324.71` |

The same path was exercised headlessly with Studio's design-time console (`bwdesign`): import, `system:listActivityTypes`, `system:validate`, and `system:export -e PriceOrderDemo.application` all succeed, and the exported EAR contains the PriceOrderDemo module jar.

### 6. Headless engine

Show the same application running without Studio:

```bash
./bin/palettekit engine --bw-home "$BW_HOME" \
  --workspace "$STUDIO_WS" --studio-launch \
  --app "$STUDIO_WS/PriceOrderDemo" --app "$STUDIO_WS/PriceOrderDemo.application"
```

The engine prints `Started BW Application [...]`; [ENGINE.md](ENGINE.md) covers the options and acceptance status.

## BW6 integration gotchas

The non-obvious requirements a "simpler SDK" has to hide - `lib/bwextension.ini`, launch-config refresh, SCR factory PID, model bundle at runtime, duplicate XSD elements, p2 versioning, typed XPath mappings, stale activity models - are documented with their fixes in [LESSONS.md](LESSONS.md).

## Next milestones

1. Studio run matrix for multi-activity starter/async palettes
2. `palettekit dev` hot reload backed by the engine
3. activity property table/spinner controls and cross-section visibility rules
4. contribution registry (search/add palettes like Flogo contributions)
5. legacy PDK project importer
