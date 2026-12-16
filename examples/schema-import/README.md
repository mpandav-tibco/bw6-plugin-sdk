# Schema Import

You will build a palette with two activities whose input, output and fault
fields are **not typed out in `palette.yaml` at all**. Instead, each activity
points at an existing XSD or WSDL file and selects one element (or one WSDL
message) from it, and PaletteKit imports the fields from there. By the end
you will know how that selection works, what PaletteKit generates from the
imported fields, which schema constructs it supports — and the exact errors
it prints for the ones it does not.

## Use case

Your team already owns the order contract. It lives in
`schemas/orders.xsd` (plus a WSDL, `schemas/service.wsdl`), it is versioned,
and other systems were built against it. Now a BusinessWorks process needs
activities that follow exactly that contract: read an order, look an order
up, and report errors in the fault shape the contract defines.

Retyping every field into `palette.yaml` would create a second copy of the
contract. The two copies would drift the first time someone renames a field
in one place and not the other. With schema import there is only one copy:
the activities' schemas *are* the contract files. When the contract changes,
you edit the XSD/WSDL, rerun `validate`, and the generated activities,
typed Java beans and your compile errors all follow from the new contract.

In the finished process, `GetOrder` receives an `OrderRequest` (order id,
customer, item lines, priority), returns the order id, the total of the item
lines and a currency, and faults with an `OrderFault` payload when the order
id is missing. `LookupOrder` shows the same idea against a WSDL contract
instead of a plain XSD.

## What you will learn

- `inputSchema` / `outputSchema` / `faultSchema` with `element` selection
  from an XSD, and with `message` selection from a WSDL:
  [Descriptor reference — Importing XSD / WSDL](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#importing-xsd--wsdl)
- Following `xs:include` of a local schema file:
  [`schemas/orders.xsd`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/schema-import/schemas/orders.xsd)
  includes
  [`schemas/common.xsd`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/schema-import/schemas/common.xsd)
- How imported fields become the usual inline field model (nested objects,
  repeating items, enumerations, optional fields):
  [Descriptor reference — Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- The `palette:` block (name, package, displayName, namespace):
  [Descriptor reference — palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- Typed fault data thrown from your logic:
  [Writing activity logic — Faults with data](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#faults-with-data)
- What `validate`, `plan`, `generate` and `build --no-install` do:
  [CLI reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/CLI/)

## Before you start

You need:

- **TIBCO BusinessWorks 6 and Business Studio.** This example was verified
  with BW 6.13; BW 6.12 works the same way for these steps.
- **Python 3.10 or newer**, used by the `palettekit` command-line tool.
- About **45 minutes** the first time you follow this page. It helps to have
  done the
  [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/) first,
  so `validate` → `generate` → `build` are not all new at once. A basic
  reading knowledge of XSD is enough: you need to recognise a global element,
  a `complexType` and a `sequence`.

`palettekit` needs to know where BW is installed. That folder is called
`BW_HOME`. Set it once per terminal:

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.13"    # your BW installation folder
    ```

=== "Windows (Git Bash)"

    ```bash
    export BW_HOME="C:/tibco/bw6/6.13"    # your BW installation folder
    ```

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.13   # your BW installation folder
    ```

All commands in this guide run from the root of the PaletteKit repository
checkout and use `./bin/palettekit`. On Windows in PowerShell use
`.\bin\palettekit.cmd` in place of `./bin/palettekit`. The Windows launcher
runs the `python` found on your `PATH`; if that is not Python 3.10+, set
`PALETTEKIT_PYTHON` to your Python executable first.

## The files in this example

```text
examples/schema-import/
  palette.yaml                            the descriptor — you edit this
  README.md                               this guide
  schemas/
    orders.xsd                            the order contract — you edit this:
                                          OrderRequest / OrderResponse /
                                          OrderFault elements and named types
    common.xsd                            shared types — you edit this:
                                          SegmentType enum and AddressType,
                                          pulled in by orders.xsd (xs:include)
    service.wsdl                          the WSDL contract — you edit this:
                                          inline types schema and messages
                                          used by LookupOrder
  logic/
    GetOrderSynchronousActivity.java      your Java logic — you edit this
    LookupOrderSynchronousActivity.java   your Java logic — you edit this
  build/                                  generated output — safe to delete,
                                          created by generate/build below
```

Only `palette.yaml`, `schemas/` and `logic/` are yours. PaletteKit creates
the files in `logic/` once and never overwrites them; it never writes into
`schemas/` at all. Everything under `build/` is regenerated on every run.

## Step 1 - Understand the descriptor

Terms used below, in plain words:

- **Palette** — the installable plugin: the drawer of activities you see in
  Studio's palette view.
- **Activity** — one reusable step you drag into a process.
- **Descriptor** — `palette.yaml`, the single file that describes the whole
  palette. It is the source of truth; everything else is generated from it.
- **XSD** — an XML schema file. It describes the shape of XML data: which
  elements exist, in which order, with which types. A **global element** is
  a named top-level element (here: `OrderRequest`). Its `complexType`
  describes its child fields.
- **WSDL** — a service contract file. Besides operations and messages, it
  usually carries an inline XSD under `wsdl:types`. A **message** groups the
  parts of one request/response/fault; a part can name an `element` (a root
  element from the inline schema) or a `type` (a bare type, no root element).
- **Fault** — the error payload an activity returns when it fails, read by
  the process in its error branch.
- **Typed bean** — the generated Java class for an input/output/fault shape
  (`GetOrderInput`, `GetOrderOutput`, `GetOrderFault`). Your logic reads and
  writes these objects; you never handle XML yourself.

First, the palette identity in `palette.yaml`:

```yaml
palette:
  name: SchemaImport
  displayName: Schema Import
  package: com.example.schemaimport
  namespace: http://example.com/bw/palette/schemaimport
  version: 1.0.0
  provider: Example
```

- `palette.name: SchemaImport` — the machine name. It becomes part of the
  activity IDs (`bw.schemaimport.getorder`) and of class names.
  `displayName: Schema Import` is the human label on the Studio drawer.
- `package` becomes the Java package and the Eclipse bundle names.
- `namespace` is the base namespace of the generated activity schemas
  (each activity gets `<namespace>/<Activity>`, e.g.
  `http://example.com/bw/palette/schemaimport/GetOrder`).
- `version` and `provider` end up in the bundle metadata Studio shows.

Now the first activity. Notice what is *missing*: there is no `input:`,
`output:` or `fault:` field list anywhere:

```yaml
activities:
  - name: GetOrder
    description: Reads an order; its input, output and fault schemas are imported from an XSD file.
    kind: sync
    inputSchema:
      file: schemas/orders.xsd
      element: OrderRequest
    outputSchema:
      file: schemas/orders.xsd
      element: OrderResponse
    faultSchema:
      file: schemas/orders.xsd
      element: OrderFault
```

- `name: GetOrder` — the activity type name. It prefixes everything
  generated: the `GetOrderInput`/`GetOrderOutput`/`GetOrderFault` schema
  elements and the Java classes.
- `kind: sync` — a normal mid-process activity: called, does its work,
  returns its output before returning.
- `inputSchema` / `outputSchema` / `faultSchema` — import one schema from a
  file instead of declaring fields inline. The rules:
  - `file` is required and is read **relative to the `palette.yaml` file**
    (here: `schemas/orders.xsd` next to it). An absolute path is kept as-is.
  - Exactly one selector is required: `element` (a global element name in an
    XSD, or in a WSDL's inline `types` schema) or `message` (a WSDL message
    name; rejected on a plain XSD file).
  - `inputSchema` and the inline `input` list are **mutually exclusive** —
    declaring both is a load error.

What does `element: OrderRequest` select? That global element in
`schemas/orders.xsd`:

```xml
<xs:element name="OrderRequest">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="customer" type="tns:CustomerType"/>
      <xs:element name="items">...</xs:element>
      <xs:element name="priority">... simpleType restriction ...</xs:element>
      <xs:element name="discountCode" type="xs:string" minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

The root element's complex type becomes the field list, in `xs:sequence`
order: `orderId` (string), `customer`, `items`, `priority`, `discountCode`.
The conversion rules that matter in this file:

- A child element with a **named complex type** (`customer` of type
  `tns:CustomerType`, declared in the same file) becomes a nested `object`
  field with `CustomerType`'s child elements as its fields.
- A **wrapper element holding a repeating child** (`items` containing
  `item` with `maxOccurs="unbounded"` of type `tns:ItemType`) becomes an
  `object` holding an `array` — exactly like writing it inline. The array
  items carry `sku`, `quantity`, `unitPrice`.
- An inline **`xs:simpleType` restriction** becomes a scalar field; its
  `xs:enumeration` facets become the field's `enum` list. Here `priority`
  gets `[LOW, NORMAL, HIGH]`.
- **`minOccurs="0"`** becomes `optional: true` (`discountCode`).
- Built-in types map onto the descriptor's scalar vocabulary: `xs:string` →
  `string`, `xs:int` → `int`, `xs:decimal` → `decimal`, and so on.

`orders.xsd` starts with `<xs:include schemaLocation="common.xsd"/>`.
`xs:include` of a **local** file (relative to the including file) is
followed, so the types in
[`schemas/common.xsd`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/schema-import/schemas/common.xsd)
are available while importing:

- `SegmentType` — a string restriction with enumerations `GOLD`, `SILVER`,
  `BRONZE`. `CustomerType.segment` uses it, so the imported `segment` field
  becomes a string with that enum.
- `AddressType` — a complex type with `street`, `city` and optional `zip`.
  `CustomerType.address` becomes a nested object with those three fields.

`element: OrderResponse` selects the output the same way (`orderId`,
`total` decimal, `currency`), and `element: OrderFault` selects the fault
(`errorCode`, `errorMsg`, both optional). The root element must have a
complex type — a simple-typed root fails with
`root element must have a complex type`.

The second activity imports from the WSDL instead:

```yaml
  - name: LookupOrder
    description: Looks an order up through a WSDL contract; schemas come from the WSDL inline types.
    kind: sync
    inputSchema:
      file: schemas/service.wsdl
      message: GetOrder
    outputSchema:
      file: schemas/service.wsdl
      element: GetOrderResponse
```

- `message: GetOrder` — `service.wsdl` declares
  `<wsdl:message name="GetOrder">` with a single part
  `element="tns:GetOrderRequest"`. PaletteKit follows the part to the
  `GetOrderRequest` global element of the inline `wsdl:types` schema and
  imports its fields (`orderId`, optional boolean `includeDetails`) as the
  input.
- `element: GetOrderResponse` — selects that global element of the inline
  schema directly, skipping the message layer (`orderId`, `total`).
- `LookupOrder` declares no `faultSchema`, so it has no fault schema at all.
  Its logic throws a plain exception instead (Step 4).

The same WSDL file also contains two messages that *cannot* be selected, on
purpose — they are the fixtures for the error messages in Step 4 and
*Troubleshooting*: `RawOrder`, whose part is `type="xs:string"` (type-typed,
no root element), and `MultiPart`, which has two parts.

### Supported and unsupported constructs

Supported (this is what the importer converts):

- `xs:sequence` and `xs:all` particles, including nested sequences;
  elements referencing a global element with `ref`.
- Named and anonymous complex types; `minOccurs="0"` → `optional: true`;
  `maxOccurs` above 1 or `unbounded` → repeating (`array`).
- Built-in scalars (`string` family → `string`, integer family → `int` /
  `long` / `short`, `decimal`, `float`, `double`, `boolean`, `date`,
  `dateTime` → `datetime`, `time`, `anyURI` → `anyuri`, binary types →
  `string`).
- `xs:simpleType` restrictions: resolved to their base scalar; string
  enumerations become the field `enum`. Other facets (`pattern`, lengths,
  ranges) have no inline representation and are ignored.
- Local `xs:include` / `xs:import` (relative to the including file).

Not supported — each raises a `ValueError` at load time naming the file, the
element and the construct: **attributes on complex types** (`xs:attribute`,
`xs:attributeGroup`, `xs:anyAttribute`), **`xs:choice`**, **`xs:any`**
wildcards, substitution groups, mixed content, **recursive types**, derived
content (`xs:complexContent` / `xs:simpleContent`), `xs:group` references,
repeating particles (only repeating *elements*), abstract elements,
enumerations on a numeric base, `xs:union` / `xs:list` simple types, and
unknown or unresolved types. Remote `schemaLocation`s (`http://...`,
`https://...`) are **not fetched**: a type that only exists in a remote
import fails as unresolved.

Element names are validated like inline field names, so an XSD element
called `order-id` fails loading even though it is legal XSD — the inline
model only accepts identifiers.

## Step 2 - Validate and plan

`validate` parses the descriptor — including importing the schema files —
and checks it. `plan` prints what would be generated, without writing
anything. Neither needs BW installed:

```bash
./bin/palettekit validate -d examples/schema-import/palette.yaml
./bin/palettekit plan -d examples/schema-import/palette.yaml
```

Real output (captured from this example):

```console
[palettekit] VALID: SchemaImport 1.0.0 (2 activities, 0 shared resources)
Schema Import 1.0.0
  package   com.example.schemaimport
  namespace http://example.com/bw/palette/schemaimport
  provider  Example

Activities (2):
  GetOrder           sync     schema=inline   in=5  out=3  fault=2
  LookupOrder        sync     schema=inline   in=2  out=2  fault=0

Shared resources (0):
  -

Generated bundles:
  design / model / runtime plugins + features (6 projects per activity, 12 total)

Per activity:
  GetOrder: signature, palette entry, SCR component, SyncActivity
  LookupOrder: signature, palette entry, SCR component, SyncActivity
```

Read the counts: `GetOrder` has `in=5` (`orderId`, `customer`, `items`,
`priority`, `discountCode` — the imported top-level fields of
`OrderRequest`), `out=3`, `fault=2`. `LookupOrder` has `fault=0` because it
declares no `faultSchema`. The plan says `schema=inline` even though no
fields are written inline: the import happens at load time and produces
exactly the inline field model, so from here on nothing distinguishes the
two spellings. Twelve Eclipse projects will be generated (design, model and
runtime bundles plus features, per activity).

## Step 3 - Generate

`generate` renders the Eclipse projects into `build/workspace/`. It does not
need BW:

```bash
./bin/palettekit generate -d examples/schema-import/palette.yaml -o examples/schema-import/build
```

Real output, trimmed:

```console
[palettekit] generated Studio help bundle com.example.schemaimport.palette.schemaimport.help
[palettekit] projects rendered at <workdir>/build/workspace
```

What was generated, per activity (shown for `GetOrder`; `LookupOrder` is the
same shape):

- `com.example.schemaimport.palette.schemaimport.design.getorder` — the
  Studio-side design bundle: palette registration, the General property
  section (this activity declares no properties, so the section is empty of
  fields), and `schema/GetOrderSchema.xsd`. Open that XSD and you will see
  `GetOrderInput`, `GetOrderOutput`, `GetOrderFault` generated from the
  imported fields: `customer` nested with the `segment` enumeration
  `GOLD/SILVER/BRONZE` (which travelled in through `common.xsd`), `address`
  nested (`street`, `city`, optional `zip`), and `items` as a wrapper
  holding the repeating `item` (`sku`, `quantity`, `unitPrice`). One
  mechanical detail: a repeating element imported this way is wrapped once
  more by the inline model, so the generated XSD nests
  `<item><item maxOccurs="unbounded">` — a wrapper in the source maps to an
  object holding an array, exactly like the inline spelling.
  `LookupOrderSchema.xsd` has only input and output elements — no fault
  element, because no `faultSchema` was declared.
- `...model.getorder` — the EMF model bundle for the activity.
- `...runtime.getorder` — the runtime bundle with the generated plumbing:
  `GetOrderActivityBase` (decodes input, calls your `execute`, encodes the
  output), the typed beans `GetOrderInput` / `GetOrderOutput` /
  `GetOrderFault` + `GetOrderFaultException`, and a copy of your
  `logic/GetOrderSynchronousActivity.java` with its package line kept in
  sync. The typed input mirrors the XSD nesting: `getCustomer()` returns an
  object with `getCustomerId()`, `getSegment()`, `getAddress()` (itself with
  `getStreet()`/`getCity()`/`getZip()`), and `getItems().getItem()` returns
  the list of item lines (`getSku()`, `getQuantity()` as `Integer`,
  `getUnitPrice()` as `BigDecimal`).

Files that are **yours**: `palette.yaml`, the three files under `schemas/`,
and the two Java files under `logic/`. Everything under `build/` is
generated and safe to delete. In particular, changing a field in
`orders.xsd` changes the beans on the next generate — your `logic/` file is
never touched, and if the new shape no longer matches your code, the
compiler lists exactly the lines to fix (Step 5).

## Step 4 - Write the activity logic

Open `logic/GetOrderSynchronousActivity.java`. This file ships with a real,
working implementation for the use case above — not a TODO stub — and it is
worth reading line by line because every line shows what the import
produced:

```java
@Override
protected GetOrderOutput execute(final GetOrderInput input) throws Exception {
    if (input.getOrderId() == null || input.getOrderId().isBlank()) {
        // Typed fault: the fault fields (errorCode/errorMsg) were imported
        // from OrderFault in schemas/orders.xsd (faultSchema).
        final GetOrderFault fault = new GetOrderFault();
        fault.setErrorCode("MISSING_ORDER_ID");
        fault.setErrorMsg("orderId must not be empty");
        throw new GetOrderFaultException("MISSING_ORDER_ID", "orderId must not be empty", fault);
    }
    // Total the repeating item lines imported from the XSD:
    // items (wrapper) -> item (repeating) -> quantity x unitPrice.
    BigDecimal total = BigDecimal.ZERO;
    if (input.getItems() != null) {
        for (final GetOrderInput.Items.Item item : input.getItems().getItem()) {
            final BigDecimal quantity = item.getQuantity() == null
                    ? BigDecimal.ZERO : BigDecimal.valueOf(item.getQuantity());
            final BigDecimal unitPrice = item.getUnitPrice() == null
                    ? BigDecimal.ZERO : item.getUnitPrice();
            total = total.add(quantity.multiply(unitPrice));
        }
    }
    final GetOrderOutput output = new GetOrderOutput();
    output.setOrderId(input.getOrderId());
    output.setTotal(total);
    output.setCurrency("USD");
    return output;
}
```

In plain words:

- `execute(input)` — the one method you implement for a `sync` activity.
  `input` is the typed bean for `OrderRequest`: `input.getOrderId()`,
  `input.getCustomer().getSegment()`, `input.getItems().getItem()` and so on
  are all read from the imported XSD shape. There is no XML in your code.
- The blank-orderId check throws a **typed fault**: build a `GetOrderFault`
  bean — its `errorCode`/`errorMsg` setters exist only because `faultSchema`
  imported `OrderFault` — and throw `GetOrderFaultException(code, message,
  data)`. In the process, the error branch reads the data as
  `$_error_GetOrder//errorCode` and `$_error_GetOrder//errorMsg`.
- The loop totals the repeating items. Note the two-step access
  `getItems().getItem()`: `items` was a wrapper element in the XSD, so it
  became an object whose `item` list is the repeating part. A missing
  wrapper (`null`) or missing numbers are treated as zero rather than
  failing — a field that is not `optional` in the XSD can still arrive as
  `null` when the process leaves it unmapped, so check what you depend on.
- All three **required** output fields are set on every path (`orderId`,
  `total`, `currency`). Leaving a required field unset faults at run time
  with a message naming the field.
- `activityConfig` is the `@Property`-injected model object behind the
  activity's property tabs. This activity declares no properties, so the
  logic never reads it — the field must still stay in the class.
- `processContext()` (on the generated base class) returns the current
  job's `ProcessContext` inside `execute(...)`, or `null` outside an engine
  execution. This logic does not need it; reach for it when you need job or
  process-instance IDs, or module/process properties. See
  [Writing activity logic — The process context](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#the-process-context-sync-and-async-activities).

`logic/LookupOrderSynchronousActivity.java` is the contrast case. It has no
fault schema, so there is no fault bean to fill — an exception thrown from
`execute` becomes a plain fault carrying its message:

```java
@Override
protected LookupOrderOutput execute(final LookupOrderInput input) throws Exception {
    if (input.getOrderId() == null || input.getOrderId().isBlank()) {
        throw new IllegalArgumentException("orderId must not be empty");
    }
    // Stand-in for a real lookup through the order service: echo the id
    // and return a zero total. Replace this body with the service call;
    // keep the required orderId/total outputs set on every path.
    final LookupOrderOutput output = new LookupOrderOutput();
    output.setOrderId(input.getOrderId());
    output.setTotal(BigDecimal.ZERO);
    return output;
}
```

A real implementation would call the order service with `getOrderId()` (and
honour the optional `includeDetails` flag) here, then map the reply onto
`LookupOrderOutput`. The shipped body is deliberately a stand-in — say so
out loud when you demo it, so nobody mistakes `total = 0` for a lookup
result.

### Break it on purpose (in a copy)

The fastest way to learn the importer's limits is to feed it something it
rejects. Copy the example to a scratch folder, add an attribute to the
`OrderResponse` complex type in the copy's `orders.xsd`:

```xml
<xs:attribute name="version" type="xs:string"/>
```

and validate the copy:

```bash
./bin/palettekit validate -d <scratch-copy>/palette.yaml
```

Real output (paths trimmed):

```console
[palettekit] INVALID: ValueError: <workdir>/schemas/orders.xsd: element 'OrderResponse': xs:attribute (attributes on complex types) is not supported
```

Every unsupported construct fails the same way: exit code 1, and a message
that names the file, the element being imported and the construct. Fix the
contract (model the data as child elements), validate again, and the error
is gone. More real messages are collected in *Troubleshooting*.

## Step 5 - Build

`build` runs `generate`, then compiles everything against your BW
installation, jars the bundles, publishes a p2 repository and assembles the
installable palette under `build/dist/`. `--no-install` stops before
anything is copied into BW or Studio:

```bash
./bin/palettekit build -d examples/schema-import/palette.yaml -o examples/schema-import/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar timestamps differ per build):

```console
[palettekit] rendering Schema Import 1.0.0
[palettekit] generated Studio help bundle com.example.schemaimport.palette.schemaimport.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.example.schemaimport.palette.schemaimport.model.getorder (cached a3a45fc780598dc3)
[palettekit] javac com.example.schemaimport.palette.schemaimport.model.getorder (11 files)
[palettekit] javac com.example.schemaimport.palette.schemaimport.design.getorder (5 files)
[palettekit] javac com.example.schemaimport.palette.schemaimport.runtime.getorder (15 files)
[palettekit] javac com.example.schemaimport.palette.schemaimport.runtime.lookuporder (13 files)
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] wrote 9 documentation file(s) to <workdir>/build/dist/palette/1.0.0/doc
[palettekit] demo archive <workdir>/build/dist/SchemaImport-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

What the build checks: the rendered workspace is internally consistent
("workspace verification"), each activity model is EMF-generated and
compiled, every Java file — including the copies of your `logic/` files with
the imported beans — compiles against BW's JDK (`javac` per bundle; the
`getorder` runtime has 15 files because the fault bean/exception and nested
`Item` classes are generated alongside your class), and the assembled
palette passes verification before it is written to
`build/dist/palette/1.0.0/`. It also writes `build/dist/SchemaImport-1.0.0.zip`,
the shareable package. This descriptor declares no `demo.appDir`, so the zip
contains no sample BW application. A `Note:` line from the compiler about
generated code is an advisory, not an error.

## Step 6 - Install

!!! warning "Not run by the author of this guide"
    The commands in this step change your BW installation. They are
    documented here from the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#pipeline-stages)
    and were not run while writing this page. Run them when you are ready to
    see the palette in Studio.

**Close Business Studio first.** Installing while Studio is open can leave
it with a half-read palette. Then run:

```bash
./bin/palettekit install -d examples/schema-import/palette.yaml -o examples/schema-import/build --bw-home "$BW_HOME"
```

A successful install copies the palette into
`$BW_HOME/bw/palettes/schemaimport/1.0.0/`, writes the link file BW reads at
startup, p2-installs the design bundles into Studio and refreshes the launch
configuration. **Restart Business Studio afterwards.** To verify the palette
landed, expand the **Schema Import** drawer in the palette view of a process
and look for `GetOrder` and `LookupOrder` (Step 7). For the full checklist
when the drawer does not appear, see
[FAQ — Palette not visible in Studio after install](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install).

## Step 7 - Use it in BusinessWorks Studio

!!! note "Not verified by the author of this guide"
    The Studio clicks below follow the
    [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio)
    and the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio).
    The author verified validate/plan/generate/build only; the Studio steps
    were not clicked through for this guide.

1. Create (or open) a BW application and a process in Studio.
2. In the palette view, expand the **Schema Import** drawer. `GetOrder` and
   `LookupOrder` are listed there.
3. Drag `GetOrder` into the process **between** two activities — for example
   a Timer starter before it and a Log activity after it. Neither activity
   has properties, so there is nothing to set on the General tab; both are
   shaped entirely by their imported schemas.
4. On the Input tab, map the `OrderRequest` fields: `orderId` (for example
   `"ORD-1"`), `customer/customerId`, `customer/segment` (pick one of
   `GOLD`/`SILVER`/`BRONZE` — the enum came from `common.xsd`),
   `customer/address/street`, `.../city`, `.../zip`, the repeating
   `items/item` entries (`sku`, `quantity`, `unitPrice` — add one entry per
   order line), `priority` (`LOW`/`NORMAL`/`HIGH`), and optionally
   `discountCode`.
5. Map the output fields (`orderId`, `total`, `currency`) into the following
   activity, for example into a Log activity's message, so you can read the
   result.
6. Run the application: right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
7. Expected result with the shipped logic: the following activity receives
   the same `orderId`, `currency` = `USD`, and `total` = the sum of
   `quantity × unitPrice` over your item lines. For two lines
   (2 × 10.00 and 1 × 5.00) that is `25.00`.
8. Try the error branch: map an empty string to `orderId` and run again.
   The activity faults with the imported fault data — the process error
   branch reads `errorCode` = `MISSING_ORDER_ID`.
9. `LookupOrder` the same way: map `orderId` and optionally
   `includeDetails`, and read `orderId`/`total`. Remember Step 4: the
   shipped logic is a stand-in that returns `total` = `0`, and a blank
   `orderId` faults with the plain message `orderId must not be empty`
   (this activity has no fault schema).

Known gotcha: after installing a new palette, a run can report a missing
bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`).
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again so Studio creates a fresh one against the
new palette.

## Step 8 - Generate and run a demo application (optional)

This descriptor declares no `demo.appDir`, but you can let PaletteKit create
a demo application with BW's headless designer. Both activities are `sync`,
so the generated process starts with a **Timer**, then the palette activity
with sample property values and simple input mappings. The palette must
already be installed (Step 6) so the designer can resolve the activity type.

!!! warning "Not run by the author of this guide"
    `test --generate-demo` drives BW's headless designer and was not run
    while writing this page. Mechanics below follow
    [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

```bash
./bin/palettekit test -d examples/schema-import/palette.yaml -o examples/schema-import/build --bw-home "$BW_HOME" --generate-demo
```

The generated application (a BW module plus an `.application` project)
lands in `examples/schema-import/build/demo-bwapp/` by default. Import both
projects into Studio (*File > Import > General > Existing Projects into
Workspace*), open the process, and run the `.application` project as in
Step 7. Keep expectations modest for `GetOrder`: complex and repeating input
fields are skipped by the demo generator, so the nested `customer`/`items`
data is for you to map by hand in Studio. Expect the Timer to start the
process and the activity to run next; a meaningful `total` appears once the
item lines are mapped (Step 4 logic sums them). No `.bwt` test is created by
`--generate-demo`.

## Try it yourself

1. **Add an output field to the contract.** Add
   `<xs:element name="trackingCode" type="xs:string" minOccurs="0"/>` to
   `OrderResponse` in `schemas/orders.xsd`. Expect: `validate` still passes,
   `plan` now shows `GetOrder ... out=4`, and after `generate` the
   `GetOrderOutput` bean has `getTrackingCode()`/`setTrackingCode()`. No
   change to `palette.yaml` was needed — then set the field in your logic if
   you want it populated.
2. **Extend an enum in the included file.** Add an `URGENT` enumeration to
   `priority` in `orders.xsd` (or a `PLATINUM` value to `SegmentType` in
   `common.xsd`). Expect: the generated `GetOrderSchema.xsd` shows the new
   enum value, and the Studio Input editor offers it for the field.
3. **Select a message that cannot be selected.** In a scratch copy, point
   `LookupOrder`'s `inputSchema` at `message: MultiPart`. Expect validate to
   fail with: `WSDL message 'MultiPart' has 2 parts; schema import needs a
   message with a single element-typed part`. Point it at `message: RawOrder`
   instead and expect the type-typed-part error from *Troubleshooting*.
4. **Declare both spellings.** Add an inline `input:` list next to
   `inputSchema:` on `GetOrder`. Expect: `validate` fails with `'input' and
   'inputSchema' are mutually exclusive; use one or the other, not both`.
   Remove the inline list to fix it.
5. **Rename the element in the XSD only.** Rename `OrderRequest` to
   `OrderRequestV2` in `orders.xsd` without touching `palette.yaml`. Expect:
   validate fails listing the global elements it did find (`OrderFault,
   OrderRequestV2, OrderResponse` in some order) — then update the
   `element:` selector to match.

After each change: `validate`, `generate`, `build --no-install`, verify,
then install and restart Studio before you judge the result in the GUI.

## Troubleshooting

All error texts below are real output captured from broken copies of this
example (paths trimmed to `<workdir>`).

| Symptom | Cause | Fix |
|---|---|---|
| `element 'OrderResponse': xs:attribute (attributes on complex types) is not supported` | The contract models data as XSD attributes, which the inline field model cannot represent | Restructure the contract: use child elements instead of attributes |
| `element 'customer': xs:choice is not supported` | The complex type uses `xs:choice`; only `xs:sequence`/`xs:all` are supported | Rewrite the particle as a sequence (make the alternatives optional with `minOccurs="0"` if they truly are exclusive) |
| `element 'NoSuchElement' not found in the schema file (global elements: OrderFault, OrderRequest, OrderResponse)` | The `element:` selector names no global element in the file | Fix the name, or add the element to the XSD; the message lists what exists |
| `activity GetOrder: 'input' and 'inputSchema' are mutually exclusive; use one or the other, not both` | Both the inline list and the `*Schema` reference are declared | Keep one spelling: delete the inline `input:` list (the imported fields are shown read-only in the designer; edit the XSD to change them) |
| `schema file not found: schemas/nope.xsd (...)` | `file:` does not resolve relative to `palette.yaml` | Check the path — it is relative to the descriptor file, not to where you run the command |
| `element 'segment': unresolved type 'tns:SegmentType' (...)` after pointing `xs:include` at `https://...` | Remote schema locations are not fetched, so types from `common.xsd` never load | Keep the included file local (relative `schemaLocation`, next to the including file) and commit it with the contract |
| `WSDL message 'MultiPart' has 2 parts; schema import needs a message with a single element-typed part` | `message:` selection needs exactly one part | Select a single-part message, or use `element:` to pick a global element of the inline types directly |
| `WSDL message 'RawOrder' part 'value' is type-typed (type='xs:string'), not element-typed; select an element with 'element:' instead` | The part names a bare type, not a root element | Use `element:` with a global element from `wsdl:types` |
| `xs:enumeration is only supported on string-based simple types (base 'xs:int' maps to 'int')` | Enumerations were put on a numeric restriction | Enumerate strings only; keep the numeric field restriction-free (other facets such as ranges are ignored) |
| `field name must be a valid identifier ...: 'order-id'` | An XSD element name contains a hyphen (legal XSD, illegal inline field name) | Rename the element in the contract to an identifier (`orderId`) |
| `VALID` never prints; a different parser error instead | A YAML mistake in `palette.yaml` (indentation, unknown key) | Read the error line, fix the descriptor, re-run `validate`. The designer (`palettekit ui`) refuses to save an invalid descriptor and shows the same error |
| Build stops with a BW/JDK error | `BW_HOME` is unset or points at the wrong folder | Set `BW_HOME` as in *Before you start* and pass `--bw-home "$BW_HOME"`. `validate`/`plan`/`generate` work without BW; `build` does not |
| The **Schema Import** drawer is missing in Studio | Studio was open during install, was not restarted, or the Studio p2 step did not run | Close Studio, re-run plain `install` (not `--no-studio`), restart Studio, then check with `palettekit doctor --bw-home "$BW_HOME"`. Full list: [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install) |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | The saved BWApplication run configuration predates this palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again to create a fresh one |
| `LookupOrder` returns `total` = `0` for every order | Expected: the shipped logic is a stand-in, not a lookup | Replace the body of `execute(...)` with the real service call (Step 4), keeping the required outputs set |

## Next steps

- [Demo Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/demo-tools/) —
  the same activity shapes written inline by hand, so you can compare the
  two spellings field for field.
- [Dynamic Schema](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/dynamic-schema/) —
  the other way to vary a schema: chosen per activity instance in the
  Input/Output Editor instead of imported from a file.
- [Descriptor reference — Importing XSD / WSDL](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#importing-xsd--wsdl) —
  the full supported/unsupported construct list.
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#faults-with-data) —
  typed faults for every activity kind.
