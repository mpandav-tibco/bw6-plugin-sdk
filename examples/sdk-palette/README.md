# SDK Palette

In this guide you build one palette the way a real connector palette is
shaped: five activities of different kinds sharing one connection resource.
You will create a starter that receives events, a sync activity that
transforms an order, a sync activity whose schema the user picks in
Studio, and two async activities (one fixed-schema, one user-picked) that
send a request and wait for the answer. At the end you will know how the
five shapes differ, what each generates, and which parts of the shipped
logic are real implementations and which are scaffolds you complete.

## Use case

A fulfilment team integrates an order-management system. An external
system publishes order events; a BW process should receive each event,
transform the order into the corporate shape, look the customer up before
shipping, and send the resulting request to a partner endpoint, waiting
for its callback before continuing. Those are four different interaction
patterns - event source, plain synchronous step, user-shaped lookup, and
send-and-wait - and they all need the same connection settings (base URL,
API key, timeout). One palette, **ACME Connect**, provides all four,
bound to one **API Connection** shared resource. That is exactly the
shape of a vendor connector palette, which is why this example is named
after it: it is the "every activity shape in one palette" descriptor.

## What you will learn

- Activity kinds - the process starter `starter`, `sync`, and `async`:
  [Kinds](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#kinds).
- Fixed (`inline`) versus user-picked (`dynamic`) schemas, and the
  Input/Output Editor tabs a dynamic activity gets:
  [Schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode).
- One shared resource bound to several activities, and the General /
  Advanced property tabs (`tab: advanced`):
  [Properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties)
  and
  [shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/).
- Nested and repeating schema fields (`object`/`array` with `fields`):
  [Schema fields](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-fields).
- The three runtime contracts - typed `execute(input)` for sync,
  `start(input, job)` with a job handle for async, and `onStart()` +
  `emit(...)` for a starter - plus `processContext()`:
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/).

## Before you start

You need:

- TIBCO BusinessWorks 6 (the palette was verified with BW 6.13; 6.12 works
  the same way) and BusinessWorks Studio, for `build`, `install` and the
  Studio steps. `validate`, `plan` and `generate` work without BW.
- Python 3.10 or newer, and this repository checked out.
- `BW_HOME` pointing at your BW 6 installation (the folder that contains
  `bw/<version>` and `studio/`).

Set `BW_HOME` in your shell before you run any command:

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.13"     # your BW 6.13 installation
    ```

=== "Windows (Git Bash)"

    ```bash
    export BW_HOME="C:/tibco/bw6/6.13"
    ```

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.13
    ```

In PowerShell, use `"$env:BW_HOME"` wherever the commands below say
`"$BW_HOME"`. Estimate about 40 minutes: the build compiles five
activities, so it takes longer than the single-activity examples.

Words used below: a **palette** is the installable plugin Studio shows as
a drawer label; an **activity** is one draggable step in a process; a
**starter** (process starter) is an activity that *starts* a process per
event instead of running inside one; a **shared resource** is a reusable
configuration object created once in a BW project and bound to activities;
an **inline** schema is fixed in the descriptor, a **dynamic** schema is
picked per activity instance in Studio's Input/Output Editor; a
**process** is the BW flow you design; an **application** is the
deployable `.application` project holding modules (processes and shared
resources).

## The files in this example

```text
examples/sdk-palette/
  palette.yaml            the descriptor - you edit this
  README.md               this guide
  logic/
    ReceiveEventEventSource.java
                          starter logic (raw-API scaffold) - you edit this
    TransformOrderSynchronousActivity.java
                          sync logic (implemented) - you edit this
    LookupCustomerSynchronousActivity.java
                          dynamic-schema sync logic (stub) - you edit this
    SendRequestAsynchronousActivity.java
                          async logic (raw-API scaffold) - you edit this
    InvokeAsyncAsynchronousActivity.java
                          dynamic-schema async logic (raw-API scaffold) - you edit this
  build/                  generated output - created by generate/build,
                          safe to delete at any time
```

The descriptor is
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/palette.yaml)
and the logic files are under
[`logic/`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic).
PaletteKit creates a missing file under `logic/` once and never overwrites
it; everything under `build/` is regenerated. One honesty note up front:
`TransformOrder` is implemented in this example, `LookupCustomer` is a
typed stub with no fields to fill, and the starter/async files are older
raw-API scaffolds that still compile and are supported - Step 4 explains
each one and shows the typed form you would write today.

## Step 1 - Understand the descriptor

Open
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/palette.yaml).
Everything after `palette:` is the point of this example: five activities
that differ only in `kind` and `schema`.

```yaml
palette:
  name: AcmeConnect
  displayName: ACME Connect
  package: com.acme.bw.connect
  namespace: http://ns.acme.com/bw/palette/connect
  version: 1.0.0
  provider: ACME Corp

sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string }
      - { name: apiKey, type: string }
      - { name: timeout, type: int, optional: true }
```

- `name` (`AcmeConnect`) drives the activity IDs - `bw.acmeconnect.receiveevent`,
  `bw.acmeconnect.transformorder`, and so on - plus bundle names and class
  prefixes. `displayName` (`ACME Connect`) is the drawer label in Studio;
  `package` becomes the Java/Eclipse names; `namespace` is the EMF URI and
  XSD base (`.../palette/connect/<Activity>` per activity); `version` and
  `provider` land in bundle metadata.
- The one shared resource, `ApiConnection` (editor title
  **API Connection**), has three fields: `baseUrl` and `apiKey` (required
  text fields) and `timeout`, an integer marked `optional: true` - in the
  model it may be absent, and a resource without a timeout is valid. Four
  of the five activities bind to it with `resource: ApiConnection`; in
  Studio each gets a picker for the configured instance, and BW injects
  that instance into the logic.

### The starter: `ReceiveEvent`

```yaml
  - name: ReceiveEvent
    kind: starter
    description: Receives an event from the external system.
    resource: ApiConnection
    properties:
      - { name: topic, label: Topic, default: "demo" }
      - { name: sequenceKey, label: Sequence Key, tab: advanced }
      - { name: customJobId, label: Custom Job Id, tab: advanced }
    output:
      - { name: eventId, type: string }
      - { name: payload, type: string }
      - { name: receivedAt, type: datetime }
```

- `kind: starter` makes this an event source, not a step: it has **no
  input** (no Input tab in Studio), and its `output` list is the event
  payload (`eventId`, `payload`, `receivedAt`). Each event your code emits
  starts one process instance with that payload.
- `topic` is a General-tab property with a default (`demo`);
  `sequenceKey` and `customJobId` carry `tab: advanced`, so they appear
  on the Advanced tab instead. Because at least one property asks for the
  Advanced tab, Studio shows one for this activity - an activity with no
  advanced properties gets no Advanced tab at all.
- `description` becomes the palette tooltip.

### Inline sync: `TransformOrder`, and dynamic sync: `LookupCustomer`

```yaml
  - name: TransformOrder
    resource: ApiConnection
    kind: sync
    schema: inline
    description: Transforms an order into the canonical shape.
    properties:
      - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
      - { name: retryCount, label: Retry Count, type: string, default: "3", tab: advanced }
    input:
      - { name: orderId, type: string }
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
    output:
      - { name: orderId, type: string }
      - { name: itemCount, type: int }

  - name: LookupCustomer
    resource: ApiConnection
    kind: sync
    schema: dynamic
    description: Looks up a customer using a user-selected schema.
```

- `TransformOrder` (`kind: sync`, `schema: inline`) has a fixed schema:
  input `orderId` plus a repeating `items` array (`itemName: item`, each
  item with `sku` and `quantity`); output `orderId` and `itemCount`. No
  Input/Output Editor tabs are generated - the descriptor *is* the schema.
  `strictMode` is a boolean checkbox property (default `"true"`) on the
  General tab; `retryCount` is a text property on the Advanced tab.
- `LookupCustomer` (`kind: sync`, `schema: dynamic`) declares **no**
  fields at all. That is deliberate: with a dynamic schema the user picks
  the input and output root elements per activity instance in Studio's
  Input/Output Editor, and the selection is stored in the activity model
  as a QName. Generation therefore adds editor classes and
  `InputElementQName`/`OutputElementQName` model attributes for this
  activity (Step 3). The descriptor lists nothing because there is no
  single fixed shape to list.

### Inline async: `SendRequest`, and dynamic async: `InvokeAsync`

```yaml
  - name: SendRequest
    kind: async
    schema: inline
    description: Sends a request and waits for the callback.
    resource: ApiConnection
    input:
      - { name: requestId, type: string }
      - { name: body, type: string }
    output:
      - { name: statusCode, type: int }
      - { name: response, type: string }

  - name: InvokeAsync
    kind: async
    schema: dynamic
    resource: ApiConnection
    description: Asynchronous invocation with a user-selected schema.
```

- `SendRequest` (`kind: async`, `schema: inline`): an async activity
  *starts* work that finishes later (here: a request waiting for its
  callback) and BDubs signals the engine when it is done. Its fixed
  schema is `requestId` + `body` in, `statusCode` + `response` out.
- `InvokeAsync` (`kind: async`, `schema: dynamic`): the same async shape
  with a user-picked schema and no declared fields - the async twin of
  `LookupCustomer`.

So the palette is a 2x2 grid plus a starter: sync/async x inline/dynamic,
and `ReceiveEvent` on top. No activity declares a `fault` schema, so in
every case an exception thrown by logic becomes a plain fault carrying
its message.

## Step 2 - Validate and plan

Run everything from the repository root:

```bash
python bin/palettekit validate -d examples/sdk-palette/palette.yaml
python bin/palettekit plan -d examples/sdk-palette/palette.yaml
```

Real output:

```text
[palettekit] VALID: AcmeConnect 1.0.0 (5 activities, 1 shared resources)
```

```text
ACME Connect 1.0.0
  package   com.acme.bw.connect
  namespace http://ns.acme.com/bw/palette/connect
  provider  ACME Corp

Activities (5):
  ReceiveEvent       starter  schema=inline   resource=ApiConnection    in=0  out=3  fault=0 advanced=2
  TransformOrder     sync     schema=inline   resource=ApiConnection    in=2  out=2  fault=0 advanced=1
  LookupCustomer     sync     schema=dynamic  resource=ApiConnection    in=0  out=0  fault=0
  SendRequest        async    schema=inline   resource=ApiConnection    in=2  out=2  fault=0
  InvokeAsync        async    schema=dynamic  resource=ApiConnection    in=0  out=0  fault=0

Shared resources (1):
  ApiConnection      API Connection (3 fields)

Generated bundles:
  design plugin + feature per activity, one model and one runtime plugin + feature (14 Eclipse projects)

Per activity:
  ReceiveEvent: signature, palette entry, SCR component, EventSource
  TransformOrder: signature, palette entry, SCR component, SyncActivity
  LookupCustomer: signature, palette entry, SCR component, SyncActivity, input editor, output editor, QName model features
  SendRequest: signature, palette entry, SCR component, AsyncActivity
  InvokeAsync: signature, palette entry, SCR component, AsyncActivity, input editor, output editor, QName model features

Shared resources:
  - ApiConnection: API Connection (3 fields) [model/design/runtime + features]
```

Read it as the recipe for Step 3: `in=0` for the starter (no input),
`advanced=2`/`advanced=1` where Advanced tabs appear, `input editor,
output editor, QName model features` only on the two dynamic activities,
and 14 projects for 5 activities - because there is one design plugin and
feature per activity, plus one model plugin/feature and one runtime
plugin/feature for the whole palette. Each activity keeps its own Java
package inside those shared bundles, so a fault in one activity's code
points at that activity's package while the palette stays one installable
unit.

## Step 3 - Generate

```bash
python bin/palettekit generate -d examples/sdk-palette/palette.yaml -o build/sdk-palette
```

Real output, trimmed:

```text
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.connect.palette.acmeconnect.help
[palettekit] projects rendered at <workdir>/build/sdk-palette/workspace
```

No `created ...` lines appear because every file under `logic/` already
exists in this example. (Delete one and the next `generate` recreates the
current typed stub and prints `[palettekit] created <path> - this file is
yours; it is never overwritten` - note that recreating a starter/async
file this way gives you the *typed* stub described in Step 4, replacing
the older raw scaffold shipped here.) In `build/sdk-palette/workspace/`
you get 14 palette projects: `...design.<activity>` and its feature per
activity, one `...model` and one `...runtime` plugin with their features,
6 shared-resource projects for `ApiConnection`, and one `.help` bundle.
Spot-check the differences the plan promised:

- `...runtime.receiveevent/.../ReceiveEventOutput.java` - the typed event
  bean; there is no `ReceiveEventInput.java` (a starter has no input).
- `...runtime.transformorder/.../TransformOrderInput.java` - the typed
  input bean, with `List<TransformOrderInput.Item>` for the repeating
  `items` (`getItems()`, `item.getSku()`, `item.getQuantity()`).
- `...design.lookupcustomer/.../LookupCustomerInputEditorSection.java`,
  `LookupCustomerOutputEditorSection.java` and
  `LookupCustomerSchemaEditorTree.java` - present **only** for the two
  dynamic activities; `inline` activities generate none. The same goes
  for `InvokeAsync`.
- One runtime class per activity under `logic/`: the five files listed in
  "The files in this example". Those, plus `palette.yaml`, are yours;
  everything under `build/` is regenerated.

## Step 4 - Write the activity logic

This palette contains all three runtime contracts. One activity is
implemented, one is a typed stub with nothing to fill, and three are
raw-API scaffolds. Walking through them in kind order shows you what you
write in each shape - and what the shipped example can and cannot do
until you complete the scaffolds.

### Sync, typed and implemented: `TransformOrderSynchronousActivity.java`

[`TransformOrderSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic/TransformOrderSynchronousActivity.java)
extends the generated `TransformOrderActivityBase`; the base class decodes
the process input into `TransformOrderInput`, calls your `execute`, and
encodes the `TransformOrderOutput` you return. You never touch XML.

- `@Property public TransformOrder activityConfig;` is injected by BW and
  exposes the General/Advanced properties named in the descriptor:
  `getStrictMode()` (the checkbox, model value `"true"` by default) and
  `getRetryCount()` (Advanced tab). Keep this field as it is.
- `input.getOrderId()` reads the mapped string; `input.getItems()` returns
  the typed rows - `List<TransformOrderInput.Item>`, never null on the
  sync typed path - each with `getSku()` (string) and `getQuantity()`
  (boxed `Integer`, so an absent value is `null`). The shipped logic
  counts the items, and in strict mode (the default) it throws
  `IllegalArgumentException` for an order with no items or an item
  without a sku - a thrown exception becomes an activity fault carrying
  that message, and the process stops there.
- `output.setOrderId(...)` and `output.setItemCount(...)` fill both
  required output fields. Leaving a required field unset is not silent:
  the activity faults naming the field. `itemCount` is an `int` in the
  schema, so the boxed `Integer` is what the setter takes.
- Inside `execute(...)` you can also call the base class's
  `processContext()` to get the current job's `ProcessContext` (job and
  process instance IDs, shared job resources, tracking info). It returns
  `null` outside a running process, so guard it. A starter has no
  `processContext()` - it runs before any process instance exists.

### Sync, dynamic-schema stub: `LookupCustomerSynchronousActivity.java`

[`LookupCustomerSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic/LookupCustomerSynchronousActivity.java)
is the typed stub already: it extends `LookupCustomerActivityBase` and
returns an empty `LookupCustomerOutput`. That is *correct* as shipped,
because a dynamic activity declares no fields - there is nothing required
to set. What differs at run time is the user's editor selection, stored
on the model and available as `activityConfig.getInputElementQName()` /
`getOutputElementQName()` (both `javax.xml.namespace.QName`, `null`
meaning "descriptor default"). The generated base does not reshape output
for you; honest logic for a real lookup branches on the selection:

```java
@Override
protected LookupCustomerOutput execute(final LookupCustomerInput input) throws Exception {
    final LookupCustomerOutput output = new LookupCustomerOutput();
    final QName selected = activityConfig.getOutputElementQName();
    if (selected != null && "CustomerDetail".equals(selected.getLocalPart())) {
        // Fill the fields of this element - in a real connector this is
        // where you would branch on the picked schema and use the
        // injected ApiConnection resource (baseUrl, apiKey, timeout).
    }
    return output;
}
```

### Async, raw-API scaffold: `SendRequestAsynchronousActivity.java` and `InvokeAsyncAsynchronousActivity.java`

[`SendRequestAsynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic/SendRequestAsynchronousActivity.java)
and
[`InvokeAsyncAsynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic/InvokeAsyncAsynchronousActivity.java)
were created against the raw BW async API: they extend `AsyncActivity<N>`
directly and implement `execute(input, processContext, controller)` by
calling `controller.setDone(state)` when the work finishes, `postExecute(jobId, ...)`
to return the stored result, and `cancel(...)` to stop outstanding work.
They compile and are supported exactly as shipped - the generated typed
beans and base class sit beside them unused. But they are scaffolds, not
implementations: `execute` immediately calls `controller.setDone(null)`
and `postExecute` returns `null`, so a process that wires `SendRequest`
expecting `statusCode`/`response` today gets no meaningful output. Say it
plainly so nobody builds a process on it unknowingly.

The typed form PaletteKit generates for a new async activity replaces the
raw lifecycle with one method and a job handle - complete the job exactly
once, park it with `job.setPending(timeoutMs)` first if the work finishes
after `start` returns:

```java
@Override
protected void start(final SendRequestInput input, final SendRequestJob job) throws Exception {
    // Send the request using the injected ApiConnection resource
    // (property.getBaseUrl(), property.getApiKey(), ...), then:
    final SendRequestOutput output = new SendRequestOutput();
    output.setStatusCode(200);
    output.setResponse("...");            // the real callback body
    job.complete(output);                  // exactly once
}
```

`processContext()` is available inside `start(...)` as well (null outside
an engine execution, and null on the thread that completes a parked job
later). To adopt the typed contract in this example: delete the file
under `logic/`, re-run `generate` (Step 3), and move your work into
`start(input, job)`. `InvokeAsync` migrates the same way, with no fields
to fill and the same QName getters as `LookupCustomer` if the picked
element matters. This guide did not perform that migration in the shipped
files, so the snippet above is the documented typed shape, not code this
example ran.

### Starter, raw-API scaffold: `ReceiveEventEventSource.java`

[`ReceiveEventEventSource.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sdk-palette/logic/ReceiveEventEventSource.java)
extends BW's `EventSource<N>` directly: `init(kind)` prepares the
trigger, `start()` begins emitting, `stop()`/`destroy()` shut it down,
`isStarted()` reports state. It is wired to the descriptor (the `topic`
property and the typed `ReceiveEventOutput` bean are generated), and it
compiles - but its `start()` body is a TODO with the emit call commented
out, so **as shipped it starts no process instances**. A process whose
starter is `ReceiveEvent` will simply never fire until you implement it.
There is no `processContext()` here by design; `eventSourceContext`
(XML processing context, module/process properties) is the available
handle, and the process instance each event creates gets its own context
when it reaches a following activity.

The typed form for a new starter keeps the lifecycle in the generated
base and asks you for one hook - call `emit(output)` once per event, and
the base raises it as a process start (a required output field left unset
makes `emit` throw `IllegalStateException`):

```java
@Override
protected void onStart() throws ActivityLifecycleFault {
    final ReceiveEventOutput event = new ReceiveEventOutput();
    event.setEventId("evt-1");
    event.setPayload("...");                                  // real payload here
    event.setReceivedAt(java.time.LocalDateTime.now().toString());
    emit(event);                                              // starts one process instance
}
```

In a real connector `onStart` subscribes to the external system (using
the `ApiConnection` resource) and emits from its callbacks, polling
`isStarted()` while producing events. Again: documented shape, not
shipped code - the example keeps the raw scaffold so you can see the
difference, and Step 7 below is written accordingly.

### The shared resource

All five activities declare `resource: ApiConnection`. In a typed stub
for a new activity, PaletteKit adds an injected field next to
`activityConfig` - the code reads the picked instance through getters
per field (`getBaseUrl()`, `getApiKey()`, `getTimeout()`), with passwords
already decrypted. The shipped raw starter/async files do not declare
such a field; if you complete them, add the injection exactly as in the
[UI Showcase logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/),
or read the values through the generated base of the typed form. One
activity instance serves every running process instance, so never keep
per-call state in fields - use the resource's shared state
(`getSharedState()`) for things like an HTTP client or a token cache.

## Step 5 - Build

```bash
python bin/palettekit build -d examples/sdk-palette/palette.yaml -o build/sdk-palette --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (the middle javac/jar/feature lines are shortened;
the design lines repeat once per activity, and EMF cache hashes vary per
build):

```text
[palettekit] rendering ACME Connect 1.0.0
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.acme.bw.connect.palette.acmeconnect.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.connect.palette.acmeconnect.model (acmeconnect.activity.transformorder.genmodel, cached ...)
[palettekit] javac com.acme.bw.connect.sharedresource.apiconnection.model (10 files)
[palettekit] javac com.acme.bw.connect.palette.acmeconnect.model (55 files)
[palettekit] javac com.acme.bw.connect.palette.acmeconnect.design.receiveevent (6 files)
[palettekit] javac com.acme.bw.connect.palette.acmeconnect.design.sendrequest (5 files)
[palettekit] javac com.acme.bw.connect.palette.acmeconnect.runtime (66 files)
[palettekit] feature com.acme.bw.connect.palette.acmeconnect.design.feature.invokeasync
[palettekit] feature com.acme.bw.connect.palette.acmeconnect.model.feature
[palettekit] feature com.acme.bw.connect.palette.acmeconnect.runtime.feature
[palettekit] feature com.acme.bw.connect.sharedresource.apiconnection.runtime.feature
[palettekit] publishing p2 repository
  Generation completed with success [5 seconds].
[palettekit] wrote 13 documentation file(s) to build/sdk-palette/dist/palette/1.0.0/doc
[palettekit] demo archive build/sdk-palette/dist/AcmeConnect-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at build/sdk-palette/dist/palette/1.0.0
```

What the build checks: the generated workspace verifies; EMF codegen runs
for every genmodel in the palette's single model bundle (cached when
unchanged); `javac` compiles every bundle against the JDK shipped with BW -
the merged model (55 files for these five activities), the design bundles
(5-6 files for the inline activities and the starter, 9 for a dynamic
activity, whose editor classes add files), and the merged runtime bundle
including your `logic/` files; jars, features and the p2 repository are
assembled with Eclipse's own publisher; the HTML guide is written (13
files); and the assembled palette is verified. `--no-install` stops
before touching your BW installation. Output lands in
`build/sdk-palette/workspace/` and `build/sdk-palette/dist/`
(`dist/palette/1.0.0/`, plus `AcmeConnect-1.0.0.zip`). `javac` `Note:`
lines are advisories about generated code, not errors.

## Step 6 - Install

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. The commands in this step and Step 7 are
documented in the CLI reference and the
[tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/).

1. **Close BusinessWorks Studio first.** Installing design bundles into a
   running Studio can leave it working with half-installed plugins.
2. Run:

   ```bash
   python bin/palettekit install -d examples/sdk-palette/palette.yaml -o build/sdk-palette --bw-home "$BW_HOME"
   ```

3. Install copies the palette to `$BW_HOME/bw/palettes/acmeconnect/1.0.0`,
   writes the `.link` file BW reads at startup, p2-installs the design
   bundles into Studio and refreshes the launch configuration. Plain
   `install` (without `--no-studio`) is what makes the drawer appear.
4. **Restart Studio.** Palette link files are read at startup.
5. Verify: expand the **ACME Connect** drawer in the palette view - all
   five activities are listed. `palettekit doctor --bw-home "$BW_HOME"`
   checks the palette link, the palette directory and
   `lib/bwextension.ini` if anything looks wrong.

## Step 7 - Use it in BusinessWorks Studio

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

Remember Step 4: `TransformOrder` is implemented; `ReceiveEvent`,
`SendRequest` and `InvokeAsync` are scaffolds, so the steps below tell
you what to *see*, including where nothing happens yet - by design of
the shipped example, not by a mistake in your project.

1. Create (or open) a BW application in Studio.
2. Create the shared resource: *Shared Resources -> New*, pick
   **API Connection**, and set `baseUrl`, `apiKey`, and optionally
   `timeout` (it may stay empty - it is optional). This one instance is
   what the activities below bind to.
3. Open a process and expand the **ACME Connect** drawer. You should see
   `ReceiveEvent`, `TransformOrder`, `LookupCustomer`, `SendRequest` and
   `InvokeAsync`. Drag `ReceiveEvent` in first: it is a starter, so it
   has no Input tab, and Studio places a starter at the head of the
   process. Set **Topic** on its General tab (default `demo`); open its
   Advanced tab to see **Sequence Key** and **Custom Job Id** there.
4. Drag `TransformOrder` after it. On the General tab select the
   **API Connection** instance you created, leave **Strict mode** ticked,
   and note **Retry Count** lives on the Advanced tab. On the Input tab,
   map an order id string to `orderId` and a list of `item` elements
   (`sku`, `quantity`) to `items`.
5. Drag `SendRequest` after that, bind the same resource, and map
   `requestId` and `body`. Drag `LookupCustomer` and `InvokeAsync` in as
   well and open their Input/Output tabs: unlike the other three, they
   show an editor where you pick the root element for this instance -
   that selection is the dynamic schema, and it is stored on the activity
   (the runtime must honour it itself, Step 4).
6. Run what is implemented first: replace `ReceiveEvent` with a Timer
   starter (or run the process from `TransformOrder`'s predecessor in a
   test process), right-click the `.application` project and choose
   **Run As > BW Application** (or **Debug As**). With input
   `orderId = "A-1"` and two items, the `TransformOrder` output is
   `orderId = "A-1"`, `itemCount = 2`. Map zero items instead and strict
   mode faults the activity with `order A-1 has no items`; untick
   **Strict mode** and the same input passes with `itemCount = 0`.
7. The rest is scaffold behaviour, expected as shipped: a process started
   by `ReceiveEvent` alone never fires (its `start()` emits nothing), and
   `SendRequest`/`InvokeAsync` complete their jobs immediately with no
   stored result, so do not expect `statusCode`/`response` values until
   you complete them as shown in Step 4 and rebuild/reinstall.

Known gotcha: after installing a new palette, delete the old
BWApplication run configuration (**Run > Run Configurations**) if a run
reports a missing bundle (`Missing Constraint: Require-Capability
com.tibco.bw.palette`). The old launch configuration points at the
previous bundle set; deleting it forces Studio to create a fresh one on
the next run.

## Step 8 - Generate and run a demo application (optional)

This step needs the palette already installed (Step 6), because it drives
BW's headless designer, which must resolve the activity types; it has not
yet been checked against a running BusinessWorks installation.

This palette has no bundled demo application (`demo.appDir` is not set),
so let PaletteKit create one:

```bash
python bin/palettekit test -d examples/sdk-palette/palette.yaml -o build/sdk-palette --bw-home "$BW_HOME" --generate-demo
```

`--generate-demo` uses BW's headless designer (`bwdesign`) to create a
module, a `.application` project and a main process under
`build/sdk-palette/demo-bwapp/`. Because `ReceiveEvent` has
`kind: starter`, it becomes the process starter; the remaining activities
are created and linked after it in descriptor order, with sample property
values and simple input mappings written into the generated process (the
headless console has no activity-configuration commands, and no `.bwt`
test is created). Generation is refused over an existing non-empty target
unless you pass `--force`, and the descriptor's own folders are never
overwritten unless you pass `--demo-dir` explicitly. Import the generated
projects into Studio and run the `.application` as in Step 7 - keeping
Step 4's warning in mind: the generated process is a wiring demo for
scaffold activities, so a quiet `ReceiveEvent` there is the shipped
behaviour, not a broken generation. See
[Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

## Try it yourself

1. **Loosen strict mode.** Change the `strictMode` default to `"false"`
   in `palette.yaml`, rebuild (`build --no-install`) and reinstall,
   restart Studio: `TransformOrder` now accepts an order with zero items
   and returns `itemCount = 0` instead of faulting.
2. **Give `TransformOrder` a fault schema.** Add
   `fault: [{ name: reason, type: string }]` to the activity. After
   `generate`, a typed fault class exists; throw it on the strict-mode
   path instead of `IllegalArgumentException` and the process error
   branch reads `$_error_TransformOrder//reason`. Re-run `plan` first -
   `fault=0` becomes `fault=1`, which is your check that the descriptor
   change landed.
3. **Freeze `LookupCustomer` to inline.** Switch its `schema` to `inline`
   and add one input and one output field. Rebuild: the Input/Output
   Editor classes disappear (compare the `javac ... design.lookupcustomer`
   file count in Step 5), Studio shows the fixed Input/Output instead of
   the editor tabs, and `plan` no longer lists editor artifacts for it.
4. **Migrate `SendRequest` to the typed async contract.** Delete
   `logic/SendRequestAsynchronousActivity.java`, run `generate`, and fill
   `start(input, job)` as in Step 4 (status code 200, echo the body) -
   then rebuild. The raw `postExecute` returning `null` is gone, and the
   activity returns real output in the Step 7 run.
5. **Make the starter emit.** Delete
   `logic/ReceiveEventEventSource.java`, run `generate`, and implement
   `onStart()` with the `emit(...)` snippet from Step 4 (one event, fixed
   id). Rebuild, reinstall, restart: running the application now starts
   a process instance from the starter - watch for exactly one start,
   not a flood, because `onStart` emits once.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ReceiveEvent` has no Input tab / nothing to map | a starter has no input signature; its `output` list is the event payload | map the following activity from the starter's *output* fields, not from an input |
| Process never starts from `ReceiveEvent` | as shipped, the raw scaffold's `start()` emits nothing (TODO in `logic/ReceiveEventEventSource.java`) | implement the emit (typed `onStart()` + `emit(...)`, Step 4), rebuild, reinstall, restart Studio |
| `SendRequest` / `InvokeAsync` return no `statusCode`/`response` | the shipped raw scaffolds call `controller.setDone(null)` and `postExecute` returns `null` | complete them (typed `start(input, job)` with `job.complete(output)`, Step 4) and rebuild - or accept the scaffold behaviour for a wiring demo |
| Properties are not where you look for them | `tab: advanced` moves a property to the Advanced tab (`sequenceKey`, `customJobId`, `retryCount`); an activity with no advanced property gets no Advanced tab at all | check the Advanced tab; add `tab: advanced` in the descriptor if you want one |
| `LookupCustomer` / `InvokeAsync` show no fields to map, or edits in the editor seem to change nothing at run time | dynamic schema: the element is picked per instance in the Input/Output Editor and stored as a QName; the selection is design-time only | pick the element for the instance; in logic, branch on `activityConfig.getInputElementQName()` / `getOutputElementQName()` - or switch the activity to `schema: inline` with declared fields |
| `TransformOrder` faults with `has no items` / `has an item without a sku` | strict mode (default `"true"`) rejects empty orders and sku-less items | map at least one item with a sku, or untick **Strict mode** |
| `TransformOrder` faults on an unset output field after you edit the logic | a required output field must be set before returning | set both `orderId` and `itemCount` (the compiler lists the lines your edit broke) |
| Build compiles more projects than expected (14 for 5 activities) | normal for this example: one design plugin + feature per activity, plus one model and one runtime plugin + feature | nothing to fix; use `plan` to see the layout before building |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | stale launch configuration from before this palette was installed | delete the old BWApplication run configuration (**Run > Run Configurations**) and run again |
| Drawer does not appear after install | Studio reads palette links at startup, or the install stopped before the Studio p2 step (`--no-studio`) | restart Studio; re-run plain `install`; check with `palettekit doctor --bw-home "$BW_HOME"` |
| Demo generation cannot resolve the activities | `--generate-demo` drives `bwdesign`, which needs the palette installed first | run Step 6, restart Studio once, then generate the demo |

## Next steps

- [UI Showcase](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/) -
  the control catalogue: every property control, conditional rules, a
  hand-written shared-resource section, a button handler, and typed
  table rows read in logic.
- [Async Activity](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/async-activity/) -
  a single async activity in the typed `start(input, job)` form, end to
  end.
- [Dynamic Schema](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/dynamic-schema/) -
  one dynamic-schema activity examined closely.
- [Starter Only](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/starter-only/) -
  the smallest starter palette, in the typed `onStart()` / `emit(...)` form.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/) -
  kinds, schema modes, properties and schema fields in full; and
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/) -
  the `logic/` boundary, async job completion, and `processContext()`.
