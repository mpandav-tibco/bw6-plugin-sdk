# BW6 extension SDK prototype - team demo

## The pitch

Today a BW6 custom plugin means: install the PDK into Studio, run a wizard,
generate six Eclipse bundles, manage a target platform, launch a child Studio,
import design/model there, import runtime/model again, and only then test.

The prototype turns that into:

```bash
palettekit build   -d palette.yaml --bw-home <BW_HOME>
palettekit install -d palette.yaml --bw-home <BW_HOME>
```

One descriptor, one command, one installable palette.

## What to show

### 1. The descriptor (`examples/demo-tools/palette.yaml`)

Everything that used to be spread across `plugin.xml`, `MANIFEST.MF`,
`feature.xml`, ecore/genmodel and three Java projects is declared once.

### 2. Generation

```bash
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o examples/demo-tools/build
```

Point out the generated projects: design/model/runtime plugins and features,
all named, wired and versioned consistently.

### 3. Build

```bash
./bin/palettekit build -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build \
  --bw-home /Users/milindpandav/tibco_home/bw6/6.12 --no-install
```

Highlight:
- compilation happens against the JDK and bundles already in BW6
- the p2 repository is produced by Eclipse's own publisher (same as TIBCO's
  installer), not by a custom format
- `dist/DemoTools-1.0.0.zip` contains the palette, the p2 repo and the sample
  application

### 4. Install

```bash
./bin/palettekit install -d examples/demo-tools/palette.yaml \
  -o examples/demo-tools/build \
  --bw-home /Users/milindpandav/tibco_home/bw6/6.12
```

This is the same p2 director operation the TIBCO installer performs for an
external palette (`install-ext-palette-design` in `bwpostinstall.xml`).

### 5. Studio

1. Restart Business Studio.
2. Import `PriceOrderDemo` and `PriceOrderDemo.application` from the demo zip
   (`demo/bw-app/`).
3. Open `PriceOrderDemo/Processes/priceorderdemo/MainProcess.bwp`.
4. The **Demo Tools** drawer contains the **PriceOrder** activity.
5. Leave `Tax Rate (%)` at `8.25`, run/debug the process.
6. The Timer input mapping builds a structured order: a `customer` with
   segment `GOLD`, three repeating `item` elements, a `SAVE10` discount code and
   express shipping.
7. Expected output:

| Field | Value |
|---|---|
| `subtotal` | `325.73` |
| `discount` | `48.86` (10% code + 5% GOLD) |
| `tax` | `22.84` (8.25%) |
| `shipping` | `25.00` (express) |
| `total` | `324.71` |

The same path was exercised headlessly with Business Studio's design-time
console (`bwdesign`): import, `system:listActivityTypes`, `system:validate`,
and `system:export -e PriceOrderDemo.application` all succeed, and the exported
EAR contains the PriceOrderDemo module jar.

## The structured activity

`PriceOrder` is deliberately shaped like a real BW connector activity:

- **Input** (`PriceOrderInput`): `orderId`, nested `customer`
  (`customerId`, `name`, enum `segment`), repeating `items/item`
  (`sku`, `quantity:int`, `unitPrice:decimal`), optional `discountCode`,
  nested `shipping` (`country`, `zip`, optional `express:boolean`)
- **Output** (`PriceOrderOutput`): `orderId`, `customerSegment`, repeating
  `lineItems/lineItem` (`sku`, `quantity`, `unitPrice`, `extendedPrice`),
  `subtotal`, `discount`, `tax`, `shipping`, `total`, `currency`
- **Fault** (`PriceOrderFault`): `errorCode`, `errorMsg`, optional `sku`
- **Property**: `Tax Rate (%)`, bound to the EMF activity model and edited in
  the General tab

## Current verification status

Done on this machine (BW6 6.12 / Business Studio 4.0 / macOS aarch64):

- [x] descriptor render
- [x] design, model and runtime bundles compile with the Studio JDK
- [x] bundles and features jar/package correctly
- [x] p2 repository published
- [x] p2 install plan verified and installed into the Studio profile
- [x] palette link file and runtime palette layout in place
- [x] palette and activity visible in BW design-time (`bwdesign`
      `system:listActivityTypes` shows `bw.demotools.priceorder`)
- [x] Studio-created BW application with structured input validates with
      0 errors and exports an EAR containing the module jar
- [x] runtime execution in Business Studio (first Echo activity):
      Timer -> Echo -> `result = "[echo] Hello from BW6"`
- [x] runtime execution of the structured `PriceOrder` activity in the
      Studio UI: `subtotal 325.73`, `discount 48.86`, `tax 22.84`,
      `shipping 25.00`, `total 324.71`

## BW6 integration gotchas (learned during the prototype)

These are the non-obvious requirements a "simpler SDK" has to hide - the
prototype's verification step now checks most of them automatically:

1. An external palette directory needs `lib/bwextension.ini`, otherwise Studio
   treats it as a normal BW install and never picks up its runtime bundles.
2. Studio bakes `runtime.target` and `BWApplication.launch` into the
   `com.tibco.bw.thor.launch` bundle at install time. A palette installed later
   is invisible to launch configurations until `setup-bwthor-launch` is re-run.
   `palettekit install` now does this automatically.
3. The runtime SCR factory PID must match the ActivityManager target filter
   `(|(component.factory=com.tibco.bw.palette.*)(component.factory=bw.palette.*))`.
   The factory PID therefore keeps the `com.tibco.bw.palette.` prefix even when
   the palette's own package is customer-specific.
4. The palette runtime needs both the runtime bundle and the model bundle.
5. The activity XSD must not define an element twice; the process embeds the
   schema and the engine loads the palette schema into the same schema set.
6. p2 keys artifacts by version. A palette rebuilt with the same version is
   silently not reinstalled - every build now gets a fresh `.qualifier`
   timestamp and the old version is uninstalled first.
7. Studio-generated input mappings must use typed XPath constructors
   (`xs:int()`, `xs:decimal()`, `xs:boolean()`) for typed schema elements;
   literal text nodes are rejected by the validator.
8. After changing the activity model, re-create the activity or re-import a
   fresh sample application. A process saved against an older model can lose
   its `<value ...>` activity configuration and fail inside BW's runtime
   configurator.

## Next milestones

1. `palettekit dev` - embedded engine harness, hot palette swap, no child Studio
2. descriptor-driven design-time property UI for more control types
3. starter/event-source activities and shared resources
4. multiple activities per palette
5. JUnit 5 test extension against the embedded engine
6. contribution registry (search/add palettes like Flogo contributions)
7. legacy PDK project importer
