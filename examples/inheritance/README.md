# Inheritance

You will build a palette in which two activities — and one shared resource —
**inherit their common parts from abstract templates** instead of repeating
them. The templates (`BaseCall` and `BaseConnection`) are validated but
never generated; only the concrete children (`FetchOrder`, `SubmitOrder`,
`ApiConnection`) reach Studio. By the end you will know the merge rules
exactly: which keys are inherited, which are overridden, where an overridden
entry keeps its position, and the load-time errors for unknown parents,
inheritance cycles and conflicting kinds.

## Use case

An integration team maintains several activities that all call the same
order API: one fetches an order, another submits one. Every call needs the
same things — an endpoint property, a timeout, a caller-supplied
`correlationId` on the way in, a `result` on the way out, and the same
`errorCode`/`errorMsg` fault when the call fails. The connection they share
needs the same host, port and timeout settings everywhere.

Copied into each activity, those common parts drift apart within a month:
someone raises the timeout on one activity and forgets the other, a fault
field is renamed in one place. With descriptor inheritance the common parts
are written **once**, on an abstract template. Each concrete activity
declares only what makes it different (its own input field, its own retry
count, a longer timeout where needed), and the loader merges template and
child into the ordinary activity before anything is generated.

In the finished palette, Studio shows exactly two activities — `FetchOrder`
and `SubmitOrder` — and one shared resource, `API Connection`. There is no
`BaseCall` activity to drag and no `Base Connection` resource to create:
templates exist only in `palette.yaml`.

## What you will learn

- `abstract: true` templates and `extends: <Name>` with merge-by-name
  semantics ([Descriptor reference — Inheritance](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#inheritance))
- Inheritance for shared resources as well as activities:
  [Descriptor reference — sharedResources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
- Activity properties, including `tab: advanced`:
  [Descriptor reference — Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
- Merged input/output/fault schemas:
  [Descriptor reference — Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields)
- The `palette:` block (name, package, displayName, namespace):
  [Descriptor reference — palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- Typed fault data and the sync contract:
  [Writing activity logic — A sync activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#a-sync-activity)
  and [Faults with data](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#faults-with-data)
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
  so `validate` → `generate` → `build` are not all new at once.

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
examples/inheritance/
  palette.yaml                        the descriptor — you edit this
  README.md                           this guide
  logic/
    FetchOrderSynchronousActivity.java    your Java logic — you edit this
    SubmitOrderSynchronousActivity.java   your Java logic — you edit this
  build/                              generated output — safe to delete,
                                      created by generate/build below
```

Only `palette.yaml` and `logic/` are yours. Note there is **no**
`BaseCallSynchronousActivity.java` and no `BaseConnection` logic file:
templates contribute descriptor entries only, never Java. PaletteKit
creates the two concrete logic files once and never overwrites them.

## Step 1 - Understand the descriptor

Terms used below, in plain words:

- **Palette** — the installable plugin: the drawer of activities you see in
  Studio's palette view.
- **Activity** — one reusable step you drag into a process.
- **Shared resource** — a reusable configuration object in a BW project
  (here: an API connection with host, port, timeout, API key), created once
  as an instance and bound to activities that need it.
- **Abstract template** — an activity or shared resource marked
  `abstract: true`. It is validated when the descriptor loads, but it is
  **never generated**: no bundles, no palette entry, no logic stub, and it
  is not part of the palette. Its other keys are defaults for its children.
- **`extends`** — `extends: <Name>` on a concrete entry: inherit from the
  activity or shared resource of that name (same kind of entry, same
  palette). One parent only; chains (A ← B ← C) are allowed.
- **Module property** — a property whose value can be bound to a BW module
  property instead of a literal. Activity properties and shared-resource
  fields are module properties by default (`moduleProperty` defaults to
  `true`), which is why their Studio controls show the module-property
  chooser.
- **Fault** — the error payload an activity returns when it fails, read by
  the process in its error branch.

Resolution happens at load time, before the rest of validation: the loader
expands every `extends` into an ordinary entry, and `validate`, `plan`,
`generate` and `build` only ever see the resolved entries. Merging works
like this:

- `name` is always the child's own.
- **Scalar keys** the child does not set are inherited; a child value
  overrides the parent's. This covers `description`, `kind`, `schema`,
  `resource`, `displayName`, `icon` and a few others.
- **Lists are merged by entry `name`**: `properties`, `input`, `output`,
  `fault` (activities) and `fields` (shared resources). A child entry with
  the same name **replaces the base entry in the base entry's position**;
  child additions follow afterwards in declaration order.
- `kind` is the one scalar a child may not contradict: the child's
  effective kind must equal the parent's (an omitted kind counts as the
  `sync` default on both sides).

First, the palette identity:

```yaml
palette:
  name: InheritTools
  displayName: Inherit Tools
  package: com.acme.bw.inheritancetools
  namespace: http://ns.acme.com/bw/palette/inheritancetools
  version: 1.0.0
  provider: ACME Corp
```

- `palette.name: InheritTools` — the machine name. It becomes part of the
  activity IDs (`bw.inherittools.fetchorder`) and of class names.
  `displayName: Inherit Tools` is the human label on the Studio drawer.
- `package` becomes the Java package and the Eclipse bundle names.
  `namespace` is the base namespace of the generated schemas.
  `version`/`provider` end up in the bundle metadata Studio shows.

Now the shared-resource template and its one concrete child:

```yaml
sharedResources:
  - name: BaseConnection
    abstract: true
    displayName: Base Connection
    fields:
      - { name: host, type: string, label: Host, default: localhost }
      - { name: port, type: int, label: Port, default: "8080" }
      - { name: timeout, type: int, label: Timeout (ms), default: "30000", optional: true }

  - name: ApiConnection
    extends: BaseConnection
    displayName: API Connection
    fields:
      - { name: port, type: int, label: Port, default: "8443" }
      - { name: apiKey, type: password, label: API Key, optional: true }
```

- `BaseConnection` is `abstract: true`: a template. Its three fields
  (`host` default `localhost`, `port` default `8080`, `timeout` default
  `30000`, optional) are inherited by children — but no `Base Connection`
  resource is ever generated or created in Studio.
- `ApiConnection extends: BaseConnection`. It sets its own `displayName`
  (scalar override), overrides `port` — same name, so merge-by-name
  replaces the base entry **in position 2** with default `8443` — and adds
  `apiKey` (password, optional), appended after the inherited fields.
- The resolved `ApiConnection` therefore has four fields in this order:
  `host` (localhost), `port` (**8443**), `timeout` (30000), `apiKey`. That
  order and that default are exactly what Step 3 finds in the generated
  model.

And the activity template plus its two concrete children:

```yaml
activities:
  - name: BaseCall
    abstract: true
    kind: sync
    schema: inline
    description: Base activity template shared by the concrete calls.
    resource: ApiConnection
    properties:
      - { name: endpoint, label: Endpoint, default: "https://example.com" }
      - { name: timeout, label: Timeout (seconds), type: int, default: "30", tab: advanced }
    input:
      - { name: correlationId, type: string }
    output:
      - { name: result, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: errorMsg, type: string, optional: true }

  - name: FetchOrder
    extends: BaseCall
    description: Fetches an order by id.
    properties:
      - { name: timeout, label: Timeout (seconds), type: int, default: "60", tab: advanced }
      - { name: retries, label: Retries, type: int, default: "3" }
    input:
      - { name: orderId, type: string }
    output:
      - { name: confirmation, type: string, optional: true }

  - name: SubmitOrder
    extends: BaseCall
    description: Submits an order payload.
    properties:
      - { name: retries, label: Retries, type: int, default: "5" }
    input:
      - { name: payload, type: string }
    output:
      - { name: confirmation, type: string, optional: true }
    fault:
      - { name: detail, type: string, optional: true }
```

Read `BaseCall` as "everything a call to the order API needs":

- `kind: sync` is written **explicitly**. It has to be: a parent that omits
  `kind` counts as `sync` by default, and only `sync` children may extend
  it. Declaring the kind on the template is what makes the rule checkable.
- `resource: ApiConnection` binds the concrete shared resource above. Every
  child inherits the binding. Binding directly to the **abstract**
  `BaseConnection` would be an error — an abstract resource is never
  generated — so the template binds the concrete child instead.
- `properties:` — `endpoint` lands on the **General** tab (default
  `https://example.com`); `timeout` has `tab: advanced`, so it lands on the
  **Advanced** tab (default `30`). Because at least one property declares
  `tab: advanced`, an Advanced tab exists at all.
- `input:` one required `correlationId`; `output:` one required `result`;
  `fault:` `errorCode` and `errorMsg`, both optional. In your Java code
  these become the typed beans and `activityConfig.getEndpoint()` /
  `getTimeout()` getters, unchanged by the fact that they were inherited.

`FetchOrder extends: BaseCall` then declares only its differences:

- `description` — scalar override; `FetchOrder` does not inherit the
  template's tooltip text.
- `properties:` — its `timeout` entry has the same name as the base entry,
  so it **replaces it in position 2** with default `60` (the override you
  will see in Studio's Advanced tab). `retries` is new, so it is appended
  after `endpoint`. Resolved General tab: `endpoint`, `retries`; Advanced
  tab: `timeout` = `60`.
- `input:` — `orderId` is appended after the inherited `correlationId`.
- `output:` — `confirmation` (optional) appended after inherited `result`.

`SubmitOrder extends: BaseCall` is the minimal child: `retries` default `5`
(appended after `endpoint` on the General tab), `payload` input,
`confirmation` output, and one extra fault field `detail` appended after
the inherited `errorCode`/`errorMsg`. It does **not** override `timeout`, so
it keeps the base default `30` — contrast that with `FetchOrder`'s `60` in
Step 7.

The resolved shapes, which Step 2's plan counts confirm:

| Entry | Properties (General / Advanced) | Input | Output | Fault |
|---|---|---|---|---|
| `FetchOrder` | `endpoint`, `retries`=3 / `timeout`=**60** | `correlationId`, `orderId` | `result`, `confirmation` opt | `errorCode`, `errorMsg` opt |
| `SubmitOrder` | `endpoint`, `retries`=5 / `timeout`=30 | `correlationId`, `payload` | `result`, `confirmation` opt | `errorCode`, `errorMsg`, `detail` opt |
| `ApiConnection` (fields) | `host`=localhost, `port`=**8443**, `timeout`=30000 opt, `apiKey` password opt | — | — | — |

### What the loader rejects

Inheritance mistakes are load errors, caught by `validate` before anything
is generated. Each of these was reproduced on a broken copy of this example
(real output, exit code 1):

```console
[palettekit] INVALID: ValueError: activity FetchOrder: unknown parent 'NoSuchBase' in extends; no activity with that name is declared
[palettekit] INVALID: ValueError: activity inheritance cycle detected: FetchOrder -> FetchOrder
[palettekit] INVALID: ValueError: activity inheritance cycle detected: BaseCall -> FetchOrder -> BaseCall
[palettekit] INVALID: ValueError: activity FetchOrder: kind 'async' conflicts with parent 'BaseCall' kind 'sync'; a child activity may not contradict its parent's kind
[palettekit] INVALID: ValueError: activity FetchOrder: extends 'BaseConnection', which is a shared resource, not a activity; inheritance across kinds is not supported
[palettekit] INVALID: ValueError: activity FetchOrder: extends takes a single parent name (multiple inheritance is not supported)
[palettekit] INVALID: ValueError: <workdir>/palette.yaml: activity FetchOrder: resource 'BaseConnection' is abstract and is not generated; extend it with a concrete shared resource
```

In words: the parent must exist, must be the same kind of entry (activity
extends activity, shared resource extends shared resource), must be a
single name, must not form a cycle (an entry extending itself counts), a
child may not contradict the parent's `kind`, and a concrete entry may not
bind to an abstract shared resource. An abstract entry that nobody extends
is allowed and simply unused — but a descriptor whose activities are *all*
abstract is an error, because at least one concrete activity is required.

## Step 2 - Validate and plan

`validate` parses the descriptor, resolves inheritance, and checks the
result. `plan` prints what would be generated, without writing anything.
Neither needs BW installed:

```bash
./bin/palettekit validate -d examples/inheritance/palette.yaml
./bin/palettekit plan -d examples/inheritance/palette.yaml
```

Real output (captured from this example):

```console
[palettekit] VALID: InheritTools 1.0.0 (2 activities, 1 shared resources) (2 activities, 1 shared resources from inheritance)
Inherit Tools 1.0.0
  package   com.acme.bw.inheritancetools
  namespace http://ns.acme.com/bw/palette/inheritancetools
  provider  ACME Corp

Activities (2):
  FetchOrder         sync     schema=inline   resource=ApiConnection    in=2  out=2  fault=2 extends=BaseCall advanced=1
  SubmitOrder        sync     schema=inline   resource=ApiConnection    in=2  out=2  fault=3 extends=BaseCall advanced=1

Shared resources (1):
  ApiConnection      API Connection (4 fields) extends BaseConnection

Generated bundles:
  design / model / runtime plugins + features (6 projects per activity, 12 total)

Per activity:
  FetchOrder: signature, palette entry, SCR component, SyncActivity
  SubmitOrder: signature, palette entry, SCR component, SyncActivity

Shared resources:
  - ApiConnection: API Connection (4 fields) [model/design/runtime + features]
```

Reading it:

- The `validate` line ends with `(2 activities, 1 shared resources from
  inheritance)` — the count of concrete entries that carry an `extends`.
  The first pair counts only generated entries: `BaseCall` and
  `BaseConnection` are not activities/resources of the palette.
- `FetchOrder ... in=2 out=2 fault=2 extends=BaseCall advanced=1` — counts
  **after merging**: inherited `correlationId` + own `orderId`; inherited
  `result` + own `confirmation`; inherited fault pair. `SubmitOrder` has
  `fault=3` because of its own `detail` field.
- `resource=ApiConnection` on both activities is the inherited binding.
- `ApiConnection ... (4 fields) extends BaseConnection` — the merged field
  count from Step 1's table.

## Step 3 - Generate

`generate` renders the Eclipse projects into `build/workspace/`. It does not
need BW:

```bash
./bin/palettekit generate -d examples/inheritance/palette.yaml -o examples/inheritance/build
```

Real output, trimmed:

```console
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.inheritancetools.palette.inherittools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

What was generated:

- Bundle sets for `FetchOrder` and `SubmitOrder` only — design, model and
  runtime bundles plus features per activity, with merged schemas such as
  `FetchOrderInput` (`correlationId`, `orderId`) and `FetchOrderFault`
  (`errorCode`, `errorMsg`; `SubmitOrderFault` adds `detail`). In the
  `FetchOrder` model, `timeout` carries the child's default `60`, in the
  position the base declared it; `SubmitOrder`'s model keeps `30`.
- One bundle set for `ApiConnection` (model/design/runtime + features). Its
  model exposes `getHost()`, `getPort()` (default `8443` — the override),
  `getTimeout()` and `getApiKey()`; its runtime interface is
  `ApiConnectionResource`.
- **Nothing for `BaseCall` or `BaseConnection`**: no projects, no palette
  entries, no `plugin.xml` registration, no logic stubs anywhere in the
  workspace. If you go looking for them, that absence is the proof the
  templates stayed templates.
- A generated Studio help bundle, so the palette can be installed as one
  unit.

Files that are **yours**: `palette.yaml` and the two Java files under
`logic/`. Their copies inside the runtime bundles are regenerated; your
originals are never overwritten. Template merging is a descriptor-loading
step, not Java inheritance: each concrete activity still gets its own
generated base class and its own stub extending it.

## Step 4 - Write the activity logic

Open `logic/FetchOrderSynchronousActivity.java`. It ships with a working
implementation, and it is written entirely against *merged* names — the
logic cannot tell which parts were inherited:

```java
@Override
protected FetchOrderOutput execute(final FetchOrderInput input) throws Exception {
    if (input.getOrderId() == null || input.getOrderId().isBlank()) {
        // Typed fault from the fault fields inherited from BaseCall.
        final FetchOrderFault fault = new FetchOrderFault();
        fault.setErrorCode("MISSING_ORDER_ID");
        fault.setErrorMsg("orderId must not be empty");
        throw new FetchOrderFaultException("MISSING_ORDER_ID", "orderId must not be empty", fault);
    }
    // endpoint/timeout are inherited properties; retries is FetchOrder's own.
    final String endpoint = activityConfig == null ? "" : activityConfig.getEndpoint();
    final String timeout = activityConfig == null ? "" : activityConfig.getTimeout();
    final String retries = activityConfig == null ? "" : activityConfig.getRetries();
    final FetchOrderOutput output = new FetchOrderOutput();
    output.setResult("fetched:" + input.getOrderId() + " from " + endpoint
            + " (timeout " + timeout + "s, retries " + retries + ")");
    // correlationId is the input field inherited from BaseCall.
    output.setConfirmation(input.getCorrelationId());
    return output;
}
```

Line by line:

- `execute(input)` — the one method you implement for a `sync` activity.
  `input.getOrderId()` is `FetchOrder`'s own field;
  `input.getCorrelationId()` is the field it inherited from `BaseCall`.
  Both are plain getters on the generated `FetchOrderInput` bean — there is
  no XML in your code, and no trace of the template.
- The blank-orderId check throws a **typed fault**. The `FetchOrderFault`
  bean's `errorCode`/`errorMsg` setters exist because `BaseCall` declared
  those fault fields; the process error branch reads them as
  `$_error_FetchOrder//errorCode` and `$_error_FetchOrder//errorMsg`.
- `activityConfig.getEndpoint()` and `getTimeout()` read the **inherited**
  properties (General and Advanced tabs); `getRetries()` reads
  `FetchOrder`'s own addition. The `activityConfig == null` guards keep the
  logic safe outside an engine execution — the same code path the generated
  unit tests exercise.
- `output.setResult(...)` fills the inherited required `result` field;
  `setConfirmation(...)` fills the own optional one by echoing the inherited
  `correlationId`. A required field left unset faults at run time naming
  the field, so set `result` on every path.
- `processContext()` (on the generated base class) returns the current
  job's `ProcessContext` inside `execute(...)`, or `null` outside an engine
  execution. This logic does not need it; reach for it when you need job or
  process-instance IDs, or module/process properties. See
  [Writing activity logic — The process context](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#the-process-context-sync-and-async-activities).

`logic/SubmitOrderSynchronousActivity.java` shows the other two merge
outcomes from Step 1: it *inherits* the timeout default (no override), and
its fault bean has one extra setter:

```java
if (input.getPayload() == null || input.getPayload().isBlank()) {
    final SubmitOrderFault fault = new SubmitOrderFault();
    fault.setErrorCode("MISSING_PAYLOAD");
    fault.setErrorMsg("payload must not be empty");
    fault.setDetail("payload must not be empty");   // SubmitOrder's own fault field
    throw new SubmitOrderFaultException("MISSING_PAYLOAD", "payload must not be empty", fault);
}
...
output.setResult("submitted:" + input.getPayload() + " to " + endpoint
        + " (timeout " + timeout + "s, retries " + retries + ")");
```

One deliberate non-feature: although both activities bind `ApiConnection`
via the inherited `resource:`, the shipped logic does not read the bound
resource in Java (no host/port/API-key access). A real connector would call
the API through that resource here; what matters for this example is that
the **binding itself is inherited** — you write `resource:` once on the
template, and Step 7 selects the connection per activity instance in
Studio.

When you change the template, the merged beans change under your logic and
the compiler points at whatever no longer matches — nothing is silently
dropped. Renaming `correlationId` on `BaseCall`, for instance, breaks both
concrete logic files at their `getCorrelationId()` lines, which is exactly
the drift protection you want.

## Step 5 - Build

`build` runs `generate`, then compiles everything against your BW
installation, jars the bundles, publishes a p2 repository and assembles the
installable palette under `build/dist/`. `--no-install` stops before
anything is copied into BW or Studio:

```bash
./bin/palettekit build -d examples/inheritance/palette.yaml -o examples/inheritance/build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar timestamps differ per build):

```console
[palettekit] rendering Inherit Tools 1.0.0
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.inheritancetools.palette.inherittools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.inheritancetools.palette.inherittools.model.fetchorder (cached a5d7b278b5dc4847)
[palettekit] EMF codegen com.acme.bw.inheritancetools.sharedresource.apiconnection.model (cached f0706fc92ff583e9)
[palettekit] javac com.acme.bw.inheritancetools.sharedresource.apiconnection.model (10 files)
[palettekit] javac com.acme.bw.inheritancetools.palette.inherittools.design.fetchorder (6 files)
[palettekit] javac com.acme.bw.inheritancetools.palette.inherittools.runtime.fetchorder (15 files)
[palettekit] javac com.acme.bw.inheritancetools.palette.inherittools.runtime.submitorder (15 files)
[palettekit] javac com.acme.bw.inheritancetools.sharedresource.apiconnection.runtime (3 files)
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [1 seconds].
[palettekit] wrote 10 documentation file(s) to <workdir>/build/dist/palette/1.0.0/doc
[palettekit] demo archive <workdir>/build/dist/InheritTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

What the build checks: the rendered workspace is internally consistent
("workspace verification"), each model (both activities and the shared
resource model) is EMF-generated and compiled, every Java file — including
the copies of your `logic/` files — compiles against BW's JDK (`javac` per
bundle; 15 files per activity runtime because the typed base, beans and
fault classes are generated alongside your class), and the assembled palette
passes verification before it is written to `build/dist/palette/1.0.0/`. It
also writes `build/dist/InheritTools-1.0.0.zip`, the shareable package. This
descriptor declares no `demo.appDir`, so the zip contains no sample BW
application. A `Note:` line from the compiler about generated code is an
advisory, not an error. Note what is *not* in the log: no `basecall` or
`baseconnection` bundle is compiled, because templates are never generated.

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
./bin/palettekit install -d examples/inheritance/palette.yaml -o examples/inheritance/build --bw-home "$BW_HOME"
```

A successful install copies the palette into
`$BW_HOME/bw/palettes/inherittools/1.0.0/`, writes the link file BW reads at
startup, p2-installs the design bundles into Studio and refreshes the launch
configuration. **Restart Business Studio afterwards.** To verify the palette
landed, expand the **Inherit Tools** drawer in the palette view of a
process: you should find `FetchOrder` and `SubmitOrder` — and *not*
`BaseCall` (Step 7). For the full checklist when the drawer does not appear,
see
[FAQ — Palette not visible in Studio after install](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install).

## Step 7 - Use it in BusinessWorks Studio

!!! note "Not verified by the author of this guide"
    The Studio clicks below follow the
    [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/#7-install-it-and-see-it-in-studio),
    the
    [running-and-testing guide](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#run-the-demo-application-in-studio)
    and the [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/)
    page (activities bind a shared resource by name and get a property to
    select the configured instance). The author verified
    validate/plan/generate/build only; the Studio steps were not clicked
    through for this guide.

1. Create (or open) a BW application and a process in Studio.
2. Create an **API Connection** shared resource in your module — the
   concrete child of `BaseConnection` — for example with `Host` =
   `localhost`, `Port` = `8443` (the overridden default), `Timeout (ms)` =
   `30000`, and `API Key` left empty (it is optional). There is no
   `Base Connection` resource to create; the template was never generated.
3. In the palette view, expand the **Inherit Tools** drawer. `FetchOrder`
   and `SubmitOrder` are listed; `BaseCall` is not, and that is correct.
4. Drag `FetchOrder` into the process **between** two activities — for
   example a Timer starter before it and a Log activity after it — and
   select the API Connection instance you created on the activity (the
   binding was inherited from `BaseCall`).
5. Check the properties. General tab: **Endpoint** (default
   `https://example.com`) and **Retries** (`FetchOrder`'s own, default
   `3`). Advanced tab: **Timeout (seconds)** shows **`60`** — the override
   `FetchOrder` declares over the base default `30`.
6. On the Input tab, map `correlationId` (for example `"corr-1"`) and
   `orderId` (for example `"ORD-1"`). Map the output fields (`result`,
   `confirmation`) into the following activity, for example into a Log
   activity's message.
7. Run the application: right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). Watch the Console for
   `Started BW Application`.
8. Expected result with the shipped logic: `result` =
   `fetched:ORD-1 from https://example.com (timeout 60s, retries 3)` and
   `confirmation` = `corr-1` (the inherited input field, echoed).
9. Add `SubmitOrder` the same way and compare: its Advanced **Timeout**
   shows **`30`** (inherited unchanged), **Retries** defaults to `5`, and a
   run with payload `P-7` returns `result` =
   `submitted:P-7 to https://example.com (timeout 30s, retries 5)`. That
   60-vs-30 difference is the override made visible.
10. Try the error branch: map an empty string to `orderId` (or `payload`).
    The activity faults with the inherited fault data — `errorCode` =
    `MISSING_ORDER_ID` (respectively `MISSING_PAYLOAD`).

Known gotcha: after installing a new palette, a run can report a missing
bundle (`Missing Constraint: Require-Capability com.tibco.bw.palette`).
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again so Studio creates a fresh one against the
new palette.

## Step 8 - Generate and run a demo application (optional)

This descriptor declares no `demo.appDir`, but you can let PaletteKit create
a demo application with BW's headless designer. The activities are `sync`
(not starters), so the generated process starts with a **Timer**, then the
palette activity with sample property values and simple input mappings. The
palette must already be installed (Step 6) so the designer can resolve the
activity type.

!!! warning "Not run by the author of this guide"
    `test --generate-demo` drives BW's headless designer and was not run
    while writing this page. Mechanics below follow
    [Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

```bash
./bin/palettekit test -d examples/inheritance/palette.yaml -o examples/inheritance/build --bw-home "$BW_HOME" --generate-demo
```

The generated application (a BW module plus an `.application` project)
lands in `examples/inheritance/build/demo-bwapp/` by default. Import both
projects into Studio (*File > Import > General > Existing Projects into
Workspace*), open the process, and run the `.application` project as in
Step 7. All of this example's inputs are simple strings, so the generated
demo can map sample values for them; the `result` it produces carries the
activity's endpoint/timeout/retries values, which is a quick way to see the
merge (including the `60` vs `30` timeout difference) without wiring a
process by hand. No `.bwt` test is created by `--generate-demo`.

## Try it yourself

1. **Change the base, watch one child follow and the other not.** Set
   `BaseCall`'s `timeout` default from `"30"` to `"45"`. Expect: `validate`
   passes; after generate/build, `SubmitOrder`'s Advanced tab shows `45`
   (it inherits), while `FetchOrder` still shows `60` (its override wins).
   Nothing in the concrete entries changed.
2. **Add a shared property to the template.** Add a `region` string property
   (default `eu`) to `BaseCall`'s `properties:`. Expect: after rebuild and
   reinstall, `region` appears on the General tab of *both* activities, and
   `activityConfig.getRegion()` compiles in both logic files.
3. **Add a third concrete child.** Add an activity with just a name,
   `extends: BaseCall`, a description and one input field. Expect: `plan`
   shows it with `extends=BaseCall` and the inherited counts, `validate`
   reports `3 activities ... from inheritance`, and a fresh logic stub is
   created for it — still no `BaseCall` stub.
4. **Insert an intermediate template (a chain).** Add an abstract
   `AuditedCall` that `extends: BaseCall` and adds one property, then point
   `SubmitOrder`'s `extends` at `AuditedCall`. Expect: `SubmitOrder` merges
   through the chain (base `endpoint`/`timeout`, intermediate property,
   own fields) and still builds; remove `AuditedCall` again to undo.
5. **Break the parent name, then the cycle.** Point `FetchOrder`'s `extends`
   at `NoSuchBase` and validate: expect the `unknown parent` error from
   Step 1. Then make `BaseCall` itself extend `FetchOrder` and validate
   again: expect `activity inheritance cycle detected: BaseCall ->
   FetchOrder -> BaseCall`. Fix both and validate is green again.
6. **Try binding the abstract resource.** Change `BaseCall`'s `resource:`
   from `ApiConnection` to `BaseConnection` and validate: expect
   `resource 'BaseConnection' is abstract and is not generated; extend it
   with a concrete shared resource`. Point it back at `ApiConnection`.

After each change: `validate`, `generate`, `build --no-install`, verify,
then install and restart Studio before you judge the result in the GUI.

## Troubleshooting

All error texts below are real output captured from broken copies of this
example (paths trimmed to `<workdir>`).

| Symptom | Cause | Fix |
|---|---|---|
| `activity FetchOrder: unknown parent 'NoSuchBase' in extends; no activity with that name is declared` | `extends:` names no declared activity (typo, or the parent is a shared resource name) | Fix the name; the parent must be an activity declared in the same palette |
| `activity inheritance cycle detected: FetchOrder -> FetchOrder` / `BaseCall -> FetchOrder -> BaseCall` | Entries extend each other in a loop (an entry extending itself counts) | Break the loop: templates may chain (A ← B ← C) but never cycle |
| `activity FetchOrder: kind 'async' conflicts with parent 'BaseCall' kind 'sync'; a child activity may not contradict its parent's kind` | The child declares a different `kind` than the parent's effective kind | Remove the child's `kind:` (it inherits) or change the template's `kind:` — declare `kind` explicitly on abstract bases |
| `activity FetchOrder: extends 'BaseConnection', which is a shared resource, not a activity; inheritance across kinds is not supported` | An activity extends a shared resource (or the reverse) | Extend an entry of the same kind: activities extend activities, shared resources extend shared resources |
| `activity FetchOrder: extends takes a single parent name (multiple inheritance is not supported)` | `extends:` was given a list | Pick one parent; compose further sharing with a chain of templates instead |
| `activity FetchOrder: resource 'BaseConnection' is abstract and is not generated; extend it with a concrete shared resource` | A concrete activity binds directly to an abstract shared resource | Bind the concrete child (`resource: ApiConnection`) — the binding may itself be inherited from an abstract activity |
| `timeout` still shows `30` on `FetchOrder` after editing the base default | `FetchOrder` *overrides* `timeout` (default `60`), so base edits do not reach it | Change the override on `FetchOrder`, or delete its `timeout` entry to inherit the base value again |
| `BaseCall` / `Base Connection` never appear in Studio | Expected: abstract entries are templates only — validated, never generated | Nothing to fix. Drag the concrete children (`FetchOrder`, `SubmitOrder`) and create the concrete `API Connection` resource |
| `VALID` never prints; a different parser error instead | A YAML mistake in `palette.yaml` (indentation, unknown key) | Read the error line, fix the descriptor, re-run `validate`. The designer (`palettekit ui`) refuses to save an invalid descriptor and shows the same error |
| Build stops with a BW/JDK error | `BW_HOME` is unset or points at the wrong folder | Set `BW_HOME` as in *Before you start* and pass `--bw-home "$BW_HOME"`. `validate`/`plan`/`generate` work without BW; `build` does not |
| The **Inherit Tools** drawer is missing in Studio | Studio was open during install, was not restarted, or the Studio p2 step did not run | Close Studio, re-run plain `install` (not `--no-studio`), restart Studio, then check with `palettekit doctor --bw-home "$BW_HOME"`. Full list: [FAQ](https://mpandav-tibco.github.io/bw6-plugin-sdk/faq/#palette-not-visible-in-studio-after-install) |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | The saved BWApplication run configuration predates this palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again to create a fresh one |

## Next steps

- [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/) —
  the complementary composition tool: entries loaded from other files with
  `ref:`, which combine with `extends` (a parent may live in another file).
- [Multi Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-tools/) —
  several activities in one palette *without* templates, to feel the
  difference inheritance makes.
- [Schema Import](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/schema-import/) —
  importing input/output/fault fields from XSD/WSDL instead of declaring
  them (also combinable with a template's inherited fields).
- [Descriptor reference — Inheritance](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#inheritance) —
  the full merge rules, including `customTabs`/`customSections` merging.
