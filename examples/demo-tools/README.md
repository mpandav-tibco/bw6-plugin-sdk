# Demo Tools - your first palette, end to end

In this example you build one complete BusinessWorks activity called
**PriceOrder**. It takes an order (a customer, a list of items, an optional
discount code and a shipping address), prices it, and returns the total a
checkout page would show. When you finish, the activity sits in BusinessWorks
Studio's palette drawer, and a ready-made demo process that uses it runs and
prints a priced order: subtotal `325.73`, total `324.71`.

This is the first example in the learning path, so it explains every core
idea slowly: what a *palette* is, what an *activity* does, what
*properties*, *input*, *output* and *fault* mean, and where your own Java
code lives. Later examples reuse the same ideas and only add new ones.

## Use case

An order-entry process receives orders from a web shop. Before it can book
an order it must answer one question consistently: *what does this order
cost?* The answer depends on the line items, on discounts (a `SAVE10` promo
code, a GOLD customer segment), on the sales-tax rate wherever the process
runs, and on shipping (express or standard, free over a threshold).

Instead of writing that pricing logic as a tangle of assignments inside
every process, the team packages it once as the **PriceOrder** activity.
Each process then drags the activity onto its canvas, maps the order in,
sets the tax rate once per process, and reads the priced result out. If the
pricing rules change, they change in one Java file
(`logic/PriceOrderSynchronousActivity.java`) and every process benefits.

## What you will learn

- The shape of a descriptor: the `palette:` identity block and one
  `activities:` entry - [Descriptor reference, palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- A synchronous activity with an inline schema -
  [Descriptor reference, activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#activities)
  and [schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode)
- An activity property shown in the General tab (Tax Rate) -
  [Descriptor reference, properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- Nested (`object`), repeating (`array`) and enumerated (`enum`) input and
  output fields, plus optional fields -
  [Descriptor reference, schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- A fault schema, and throwing a typed fault with data from Java -
  [Writing activity logic, faults with data](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#faults-with-data)
- The validate -> plan -> generate -> build -> install pipeline -
  [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/)
  and [Concepts, build vs install](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/#build-vs-install)
- A bundled demo application (`demo.appDir`) -
  [Descriptor reference, demo](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#demo)

Key terms, explained once here and used everywhere below:

- **Palette** - the installable plugin you are building. In Studio it appears
  as a named drawer (here, **Demo Tools**) holding activities and shared
  resources.
- **Activity** - one step you drag into a BW process. PriceOrder is a
  *synchronous* activity: the process calls it, waits, and gets an output.
- **Process starter** - an activity that *starts* a process instead of
  running inside one (the demo process uses BW's built-in Timer). PriceOrder
  is not a starter.
- **Shared resource** - a reusable configuration object (a connection, a
  login) created once in a BW project and bound to activities. This example
  has none; the [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
  example introduces one.
- **Module property** - a value stored in the BW module that a property field
  can point at, so the same process runs differently in dev and production
  without editing the process. PaletteKit property fields are module
  properties by default; in Studio you recognise them by the small
  module-property marker next to the field.
- **Process / application** - a *process* is the flow you draw in Studio; an
  *application* is the deployable package (a `.application` project plus one
  or more *modules* that hold processes) you run.

## Before you start

You need:

- **TIBCO BusinessWorks 6.12 or 6.13** with Business Studio. This guide's
  commands were run against BW 6.13; the demo process in `bwapp/` was
  authored against 6.12 and runs on both.
- **Python 3.10 or newer** (the commands below were run with Python 3.12).
  You do not need a separate JDK: `build` uses the JDK bundled with BW.
- A checkout of this repository. All commands run from the repository root.

Point the tools at your BW installation by setting `BW_HOME` - the folder
that contains `bw/<version>` and `studio/`:

```powershell
# Windows, PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Windows, Git Bash
export BW_HOME="C:/tibco/bw6/6.13"

# macOS / Linux
export BW_HOME=/path/to/tibco_home/bw6/6.12
```

In PowerShell, run the commands below as `.\bin\palettekit.cmd ...`; in Git
Bash and on macOS/Linux use `./bin/palettekit ...`. The examples below use
the `./bin/palettekit` form.

Allow about **30 minutes**: 10 minutes of reading, a few minutes for the
build, and the rest for Studio.

## The files in this example

```text
examples/demo-tools/
  palette.yaml        the descriptor - you edit this (source of truth)
  logic/
    PriceOrderSynchronousActivity.java
                      the activity logic in Java - you edit this, never overwritten
  bwapp/              a ready-made demo BW application - you run/import it, do not edit
    PriceOrderDemo/                   the module (holds the process)
      Processes/priceorderdemo/MainProcess.bwp
                      Timer -> PriceOrder, with the input already mapped
    PriceOrderDemo.application/       the .application project that deploys the module
  README.md           this guide
```

Everything under a `build/` directory you create is generated. You can
delete it at any time and regenerate it.

## Step 1 - Understand the descriptor

Open [`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/demo-tools/palette.yaml).
It has three blocks. We read them in order.

First, the palette identity and the bundled demo app:

```yaml
palette:
  name: DemoTools
  displayName: Demo Tools
  package: com.acme.bw.demotools
  namespace: http://ns.acme.com/bw/palette/demotools
  version: 1.0.0
  provider: ACME Corp

demo:
  appDir: bwapp
```

- `palette.name` (`DemoTools`) becomes the activity type id
  `bw.demotools.priceorder` and the prefix of generated class names.
- `palette.displayName` (`Demo Tools`) is the label of the drawer in Studio.
- `palette.package` is the Java/Eclipse package every generated project
  lives under.
- `palette.namespace` is the base of the XML schema namespace.
- `palette.version` / `palette.provider` appear in bundle metadata.
- `demo.appDir: bwapp` tells `build` to copy the folder next to
  `palette.yaml` into the distribution as the sample application, and tells
  `palettekit test` where the demo lives.

Second, the one activity. An activity needs a `name`; everything else is a
choice:

```yaml
activities:
  - name: PriceOrder
    description: Prices an order with line items, discounts, tax and shipping.
    property:
      name: taxRate
      label: Tax Rate (%)
      type: string
      default: "8.25"
      tooltip: Sales tax percentage applied to the discounted subtotal.
```

- `name: PriceOrder` gives the activity its type (`bw.demotools.priceorder`),
  its element names (`PriceOrderInput`, `PriceOrderOutput`,
  `PriceOrderFault`) and the logic file name
  (`PriceOrderSynchronousActivity.java`).
- `description` is the tooltip text in Studio's palette view.
- `property` declares one field in the activity's **General** tab: **Tax
  Rate (%)**. `default: "8.25"` seeds the value in new process instances.
  Note the quotes - `8.25` is text here, so YAML does not turn it into a
  number. The Java logic parses it. There are no advanced properties, so
  Studio shows no Advanced tab for this activity.

Third, the schemas - the data contract between the process and your code.
`kind` and `schema` are omitted here, which means `sync` and `inline` (the
defaults): the fields below *are* the schema, fixed at build time.

```yaml
    input:
      - { name: orderId, type: string }
      - name: customer
        type: object
        fields:
          - { name: customerId, type: string }
          - { name: name, type: string }
          - { name: segment, type: string, enum: [GOLD, SILVER, BRONZE] }
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
          - { name: unitPrice, type: decimal }
      - { name: discountCode, type: string, optional: true }
      - name: shipping
        type: object
        fields:
          - { name: country, type: string }
          - { name: zip, type: string }
          - { name: express, type: boolean, optional: true }
```

Read this as: the process must send an `orderId`, a `customer` object
(whose `segment` may only be `GOLD`, `SILVER` or `BRONZE`), one or more
`item` elements under `items`, an optional `discountCode`, and a `shipping`
object. `optional: true` means the process may leave the field out.
`array` with `itemName: item` means "repeat the `item` element", so three
items in the process become a three-element list in Java.

```yaml
    output:
      - { name: orderId, type: string }
      - { name: customerSegment, type: string }
      - name: lineItems
        type: array
        itemName: lineItem
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
          - { name: unitPrice, type: decimal }
          - { name: extendedPrice, type: decimal }
      - { name: subtotal, type: decimal }
      - { name: discount, type: decimal }
      - { name: tax, type: decimal }
      - { name: shipping, type: decimal }
      - { name: total, type: decimal }
      - { name: currency, type: string }
```

The output echoes the order id and segment, repeats the priced lines, and
carries the money amounts. Every field here is required, which has a
consequence you will meet in Step 4: if your logic forgets to set one, the
activity faults at run time instead of returning half-empty XML.

```yaml
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: errorMsg, type: string, optional: true }
      - { name: sku, type: string, optional: true }
```

The fault schema is the error payload the process receives when the
activity fails *on purpose* (for example "this SKU has quantity 0"). All
three fields are optional, so a fault may carry just a code and a message.

## Step 2 - Validate and plan

`validate` parses the descriptor and checks it; `plan` shows what will be
generated, without writing anything. Neither needs BW:

```bash
./bin/palettekit validate -d examples/demo-tools/palette.yaml
./bin/palettekit plan -d examples/demo-tools/palette.yaml
```

Real output (paths shortened):

```text
[palettekit] VALID: DemoTools 1.0.0 (1 activities, 0 shared resources)
Demo Tools 1.0.0
  package   com.acme.bw.demotools
  namespace http://ns.acme.com/bw/palette/demotools
  provider  ACME Corp

Activities (1):
  PriceOrder         sync     schema=inline   in=5  out=9  fault=3

Shared resources (0):
  -

Generated bundles:
  design plugin + feature per activity, one model and one runtime plugin + feature (6 Eclipse projects)

Per activity:
  PriceOrder: signature, palette entry, SCR component, SyncActivity
```

Read the plan line by line: one activity, `sync`, inline schema, 5 input
fields, 9 output fields, 3 fault fields; six Eclipse projects will be
generated (design/model/runtime plugins plus a feature each). If you edit
the descriptor, re-run `validate` after every edit - it is the cheapest
check there is.

## Step 3 - Generate

`generate` renders the Eclipse projects into the output directory. It needs
no BW installation. The `-o build` directory is disposable output:

```bash
./bin/palettekit generate -d examples/demo-tools/palette.yaml -o build
```

Real output:

```text
[palettekit] generated Studio help bundle com.acme.bw.demotools.palette.demotools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

Under `build/workspace/` you now have the design, model and runtime
projects. Two things to open:

- `...design/schema/PriceOrderSchema.xsd` - the XML schema generated from
  the field lists in Step 1, including the `GOLD/SILVER/BRONZE` enumeration
  and the repeating `item` element.
- `...runtime/.../PriceOrderInput.java` and `PriceOrderOutput.java` - typed
  Java beans for the input and output. Your logic reads and writes these
  instead of XML.

What is *yours* versus generated: `palette.yaml` and everything under
`logic/` are yours. `build/` is regenerated on every run - never edit it.
If a logic file is missing, `generate` creates it once and prints
`[palettekit] created ... - this file is yours; it is never overwritten`.
In this example the logic file already exists and is a real implementation,
which Step 4 walks through.

## Step 4 - Write the activity logic

Open [`logic/PriceOrderSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/demo-tools/logic/PriceOrderSynchronousActivity.java).
A sync activity implements exactly one method, `execute(input)`, and
returns a typed output object. This example's implementation is complete -
here is what each part does.

The class extends a generated base class and receives its configuration
through an injected field:

```java
public class PriceOrderSynchronousActivity<N> extends PriceOrderActivityBase<N> {

    @Property
    public PriceOrder activityConfig;
```

`activityConfig` is the property object the engine fills in from the
General tab. `activityConfig.getTaxRate()` is the **Tax Rate (%)** field
from Step 1. Keep this field exactly as it is - the engine injects into it
by name.

The method starts by reading what it needs, tolerating absent optional
data (`customer` and `shipping` may be null if the process did not map
them):

```java
final String segment = input.getCustomer() == null ? null : input.getCustomer().getSegment();
final boolean express = input.getShipping() != null
        && Boolean.TRUE.equals(input.getShipping().getExpress());
```

Then it validates, and fails *with data*. Because the descriptor declares a
fault schema, PaletteKit generated a `PriceOrderFault` bean and a
`PriceOrderFaultException`. Throwing the exception puts `errorCode`,
`errorMsg` and `sku` into the fault variable the process can read in its
error branch:

```java
if (input.getItems().isEmpty()) {
    final PriceOrderFault fault = new PriceOrderFault();
    fault.setErrorCode("EMPTY_ORDER");
    fault.setErrorMsg("Order [" + input.getOrderId() + "] contains no items");
    throw new PriceOrderFaultException(fault.getErrorCode(), fault.getErrorMsg(), fault);
}
```

The pricing loop reads each item's typed getters and builds the output
line items. `getItems()` is never null (it is an empty list when the
process sent no items) - that is why the empty check above works:

```java
for (PriceOrderInput.Item item : input.getItems()) {
    final int quantity = item.getQuantity() == null ? 0 : item.getQuantity();
    if (quantity <= 0 || item.getUnitPrice() == null) {
        // typed fault with errorCode INVALID_QUANTITY / MISSING_PRICE and the sku
        ...
    }
    final BigDecimal extended = item.getUnitPrice().multiply(BigDecimal.valueOf(quantity));
    subtotal = subtotal.add(extended);
    ...
    output.getLineItems().add(line);
}
```

Money is `BigDecimal` end to end, rounded to two places with
`RoundingMode.HALF_UP` (the `money(...)` helper). Discounts: a code
starting with `SAVE` takes 10% off the subtotal, a `GOLD` segment takes a
further 5%, capped at the subtotal. Tax comes from the property, parsed
from its text value:

```java
final BigDecimal taxRate = activityConfig == null ? BigDecimal.ZERO : parseRate(activityConfig.getTaxRate());
final BigDecimal tax = taxable.multiply(taxRate).divide(HUNDRED, 2, RoundingMode.HALF_UP);
```

Shipping is `25.00` express / `10.00` standard, free from `500.00`
subtotal. Finally every required output field is set - remember, leaving
one unset faults the activity - and the total is
`taxable + tax + shipping`.

Two things this logic deliberately does *not* do, so you know where they
live: it never touches XML (the generated base class decodes the process
input into `PriceOrderInput` and encodes the returned bean), and it does
not use `processContext()`. That accessor exists on the generated base for
sync and async activities and returns the current job's `ProcessContext`
(or `null` outside an engine execution); pricing an order simply does not
need job identity or process resources.

If you ever start from the generated stub instead: the stub returns an
empty output, and because output fields are required, an unedited stub
faults at run time with "Required output field ... is not set". Replace the
body of `execute()` as this file does. [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/)
covers the boundary in full.

## Step 5 - Build

`build` generates, compiles everything with BW's bundled JDK, publishes a
p2 repository (the Eclipse update-site format Studio installs palettes
from) and assembles the palette. `--no-install` stops before touching your
BW installation:

```bash
./bin/palettekit build -d examples/demo-tools/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar lines collapsed):

```text
[palettekit] rendering Demo Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.demotools.palette.demotools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.demotools.palette.demotools.model (cached ...)
[palettekit] javac com.acme.bw.demotools.palette.demotools.model (11 files)
[palettekit] javac com.acme.bw.demotools.palette.demotools.design (5 files)
[palettekit] javac com.acme.bw.demotools.palette.demotools.runtime (15 files)
[palettekit] jar com.acme.bw.demotools.palette.demotools.design_1.0.0.<timestamp>.jar
[palettekit] feature com.acme.bw.demotools.palette.demotools.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] demo archive .../build/dist/DemoTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at .../build/dist/palette/1.0.0
```

The build checks your work as it goes: the generated workspace is verified
before compilation, every project is compiled with `javac` (so a typo in
`logic/` fails here, with the file and line named), and the assembled
palette is verified before the command reports success. Results land in
`build/dist/`: the palette under `palette/1.0.0/`, the p2 repository inside
it, the demo application under `demo/bw-app/`, and a shareable
`DemoTools-1.0.0.zip` with both.

## Step 6 - Install

Close Business Studio first - installing replaces palette bundles that a
running Studio has loaded. Then install, and restart Studio afterwards:

```bash
./bin/palettekit install -d examples/demo-tools/palette.yaml -o build --bw-home "$BW_HOME"
```

A successful install copies the palette into `$BW_HOME`, p2-installs the
design bundles into Studio, refreshes the launch configuration, and prints
two reminders: restart Business Studio to see the palette, and delete any
existing Studio BWApplication run configuration (Run > Run Configurations)
before the next run - an old configuration keeps the bundle list from when
it was created and would miss the new runtime bundles
(`Missing Constraint: Require-Capability com.tibco.bw.palette`).

To verify: after restarting Studio, open the Palette view and expand the
**Demo Tools** drawer. **PriceOrder** should be listed there.

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. This guide documents the step from
[Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/)
and the install command's own output text.

## Step 7 - Use it in BusinessWorks Studio

The fastest way to see PriceOrder work is the bundled demo application,
which already contains a process wired for you: a Timer starter feeding
PriceOrder with a fully mapped order. These steps follow
[Running and testing, Run the demo application in Studio](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio).

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio (Step 6) and confirm the **Demo Tools** drawer
   contains **PriceOrder**.
2. Import the demo application: *File > Import > General > Existing
   Projects into Workspace*, pointing at `build/dist/demo/bw-app/` (or the
   same folder inside `DemoTools-1.0.0.zip`). Import both projects:
   `PriceOrderDemo` (the module) and `PriceOrderDemo.application`.
3. Open `PriceOrderDemo/Processes/priceorderdemo/MainProcess.bwp`. You
   should see a Timer wired into PriceOrder. The Timer's output mapping
   already builds the input: order `ORD-1001`, customer `C-42` "Ada
   Lovelace" with segment `GOLD`, three items (`SKU-A` 2 × 19.99, `SKU-B`
   1 × 249.50, `SKU-C` 5 × 7.25), discount code `SAVE10`, express
   shipping from `US 94043`.
4. Select the PriceOrder activity and open its General tab. Leave
   **Tax Rate (%)** at `8.25`.
5. Right-click the `PriceOrderDemo.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
6. Read the PriceOrder output. With the demo mapping and `8.25` tax you
   should see: subtotal `325.73`, discount `48.86` (10% code + 5% GOLD),
   tax `22.84`, shipping `25.00` (express), total `324.71`, currency `USD`.
7. Change **Tax Rate (%)** to `10` and run again: tax becomes `27.69` and
   the total `329.56`. You have just driven the logic through a property.

Known gotcha, restated because it bites everyone once: if a run after
installing a new palette version fails with `Missing Constraint:
Require-Capability com.tibco.bw.palette`, an old BWApplication run
configuration is being reused. Delete it under *Run > Run Configurations*
and run again so Studio builds a fresh one.

To use PriceOrder in your *own* process instead: create a module and an
application, drag **PriceOrder** from the Demo Tools drawer into a process,
set Tax Rate in its General tab, map the input fields in its Input tab
(customer, items and shipping are nested/repeating, so map whole elements),
run, and read the output in the Output tab or a following activity.

## Step 8 - Generate and run a demo application (optional)

This example already ships a demo application (`bwapp/`), so Step 7 is the
normal path. If you delete `demo.appDir` or want a freshly generated
application instead, `palettekit test --generate-demo` drives BW's own
headless designer to create a module, an `.application` project and a
process (Timer starter + PriceOrder, with sample property values and simple
input mappings written into the process), then validates it. The palette
must already be installed (Step 6) so BW can resolve the activity type:

```bash
./bin/palettekit test -d examples/demo-tools/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

The generated projects land in `build/demo-bwapp/` by default - the
descriptor's `demo.appDir` is only read, never overwritten (pass
`--demo-dir` with `--force` to write elsewhere). No `.bwt` test is created.
Import `build/demo-bwapp/` projects into Studio and run as in Step 7, or
see [Running and testing, Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

This step drives BW's headless designer and has not yet been checked
against a running BusinessWorks installation; the behaviour above is as
documented in
[Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/).

## Try it yourself

Each exercise takes a couple of minutes. Re-run `validate` (and
`build --no-install` where noted) after editing, then reinstall and restart
Studio before judging the result in a process.

1. **Add a property.** Add an `advanced` boolean property `freeShipping`
   (label "Free shipping over threshold", default `"false"`), rebuild, and
   confirm an Advanced tab appears on the activity - it is generated only
   when a property asks for it. Read it in `execute()` via
   `activityConfig.getFreeShipping()`.
2. **Change a discount rule.** In `logic/`, make the `SAVE` code take 20%
   instead of 10% (`TEN_PERCENT` -> `0.20`). Rebuild with
   `build --no-install`, reinstall, rerun the demo: discount becomes
   `81.43` (20% + 5% GOLD of `325.73`) and total drops accordingly. This
   proves logic edits need no descriptor change.
3. **Add a fault case.** Throw the typed fault with code `TAX_RATE_MISSING`
   and a message when the Tax Rate property is empty, instead of silently
   taxing at 0. Clear the Tax Rate in a process, run, and read
   `errorCode`/`errorMsg` from the fault variable in the error branch.
4. **Make a field optional.** Set `optional: true` on the output `currency`
   field, regenerate, and watch `plan`/`generate` accept it; the XSD gains
   `minOccurs="0"`. Then revert - required output fields are the safer
   default because unset ones fault loudly.
5. **Rename the drawer.** Change `palette.displayName` to `Shop Tools`,
   rebuild and reinstall: the drawer label follows the descriptor, while
   the activity type id (`bw.demotools.priceorder`) is unchanged, so
   existing processes keep working.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ...` during `validate` | Descriptor typo or YAML indentation error; the message names the line | Fix the named line (two-space indentation; quote values like `"8.25"`), re-run `validate` |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` on `build` | `BW_HOME` unset in this shell | Set it as in *Before you start*, or pass `--bw-home "$BW_HOME"` |
| Palette drawer not visible after install | Studio still running during install, or install stopped before the Studio step, or you looked in a drawer named after the folder | Close Studio, install, restart; the drawer is **Demo Tools** (`palette.displayName`). `palettekit doctor --bw-home "$BW_HOME"` checks the install |
| Run fails with `Missing Constraint: Require-Capability com.tibco.bw.palette` | Old BWApplication run configuration kept its bundle list | Delete it under *Run > Run Configurations*, then run again |
| Activity faults: "Required output field '...' is not set" | Logic returned without setting a required output field (classic symptom of an unedited stub) | Set every required output field in `execute()`; see Step 4 |
| Fault `EMPTY_ORDER` / `INVALID_QUANTITY` in the demo process | The process mapping sent no items, or an item with quantity 0 / no price | Check the input mapping on the PriceOrder activity (Input tab); the fault variable carries `errorCode`, `errorMsg`, `sku` |
| Tax is `0` or the activity faults on a non-numeric tax rate | Tax Rate property holds text; `parseRate` parses it as a decimal | Enter a plain number such as `8.25` in **Tax Rate (%)** |
| Demo import fails / activity shows as unresolved in `MainProcess.bwp` | Palette not installed yet, or only the module was imported without its `.application` project | Install the palette and restart Studio first (Step 6), then import both `PriceOrderDemo` and `PriceOrderDemo.application` |

More symptoms are covered by the [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/).

## Next steps

- [Multi Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-tools/)
  - two activities in one palette, one with a dynamic schema.
- [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
  - splitting a large descriptor across files with `ref:`, plus shared
  resources.
- [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/) -
  palette, activity, starter, shared resource, schema, build vs install.
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/)
  - typed beans, faults, `processContext()`, async and starter activities.
- [Tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/) - the
  10-minute first activity, if you want the shortest possible loop.
