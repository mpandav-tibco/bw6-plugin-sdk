# PaletteKit demo - presenter script

## The pitch

Today a BW6 custom plugin means: install the PDK into Studio, run a wizard, generate six Eclipse bundles, manage a target platform, launch a child Studio, import design/model there, import runtime/model again, and only then test.

PaletteKit turns that into one descriptor and two commands:

```bash
palettekit build   -d palette.yaml --bw-home "$BW_HOME"
palettekit install -d palette.yaml --bw-home "$BW_HOME"
```

One descriptor, one command, one installable palette.

## Cue card

### 1. Descriptor (`examples/demo-tools/palette.yaml`)

`plugin.xml`, `MANIFEST.MF`, `feature.xml`, ecore/genmodel and three Java projects collapse into one file. The vocabulary is in [DESCRIPTOR.md](DESCRIPTOR.md).

### 2-4. Build and install

`palettekit build` compiles against the JDK and bundles already in BW6 and
produces the p2 repository with Eclipse's own publisher; `palettekit install`
runs the same p2 director operation as TIBCO's external-palette install
(PaletteKit's generated Universal Installer templates use the
`install-ext-palette-design` target, `palettekit/packaging.py`). Commands and
stage details are in [running-and-testing.md](running-and-testing.md).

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

The demo README generated into the zip also carries a headless `bwdesign`
console recipe (`system:import`, `system:validate`, `system:export -e
PriceOrderDemo.application`); `palettekit test --generate-demo --demo-export`
runs the validate/export steps. Whether the exported EAR contains the
PriceOrderDemo module jar has not been checked in-repo - verify it on a real BW
install.

### 6. Headless engine

```bash
./bin/palettekit engine --bw-home "$BW_HOME" \
  --workspace "$STUDIO_WS" --studio-launch \
  --app "$STUDIO_WS/PriceOrderDemo" --app "$STUDIO_WS/PriceOrderDemo.application"
```

The engine prints `Started BW Application [...]`; [ENGINE.md](ENGINE.md) covers
the options and acceptance status.
