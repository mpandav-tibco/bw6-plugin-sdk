# Multi Shared Resource Demo (Messaging Demo)

You will build a small messaging palette called **Messaging Demo** with two
shared resources — a client connection for sending and a listener connection
for receiving — and two activities, one bound to each resource. By the end you
will know what a shared resource is, how one palette can carry several of them,
and how activity code reads the connection settings the user picked in Studio.

A **shared resource** is a reusable configuration object that lives in a
BusinessWorks (BW) project: a host, a port, credentials, timeouts. You create
it once, and activities *bind* to it by name, so ten activities can share the
same connection settings without anyone typing them ten times. If the server
moves, you edit the shared resource, not every activity.

In this example the two shared resources are deliberately different shapes:

- `ClientConnection` — plain fields (host, port, username, password).
- `ListenerConnection` — plain fields plus a field that points at a built-in
  BW **SSL Client** shared resource, shown only when a checkbox is on.

Both activities are teaching demos, not a real messaging client: the sender
reports where a message *would* go, and the starter emits one "listening"
event when it starts. The point is the wiring — descriptor → generated editor
→ injected runtime object — which is exactly what a real connector does.

## Use case

A small order team sends order confirmations to a message queue and also
listens for payment confirmations coming back. Both directions use the same
broker product, but they are configured differently: outgoing uses a client
login, incoming listens on a socket and needs TLS. A developer builds one
"Messaging Demo" palette with a `SendMessage` activity for the outgoing side
and a `ReceiveMessage` starter for the incoming side. Each activity binds to
its own shared resource (`ClientConnection` / `ListenerConnection`), so
operations can point the sender at the test broker and the listener at
production — with TLS — without touching the process.

## What you will learn

- Declaring **two** shared resources in one descriptor, each with its own
  fields, sections and defaults —
  [shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
  and
  [shared-resource field keys](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#shared-resource-field-keys).
- Binding an activity to a resource with `resource: <Name>` and adding the
  picker property the user sets in Studio —
  [activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#activities)
  and
  [properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties).
- Referencing a built-in BW resource (SSL Client) from a field with
  `resourceType`, shown conditionally with `visibleWhen` —
  [native BW resource references](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#native-bw-resource-references).
- How many Eclipse projects one palette with two resources and two activities
  generates, and where each piece lands —
  [concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/).
- Writing typed sync activity logic and a typed starter, and reading an
  injected shared resource safely —
  [writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/).

## Before you start

- TIBCO BusinessWorks 6 (6.12 or 6.13) and Business Studio, for `build` and
  the Studio steps. Validation, planning and generation also work without BW.
- Python 3.10 or newer.
- `BW_HOME` pointing at your BW installation (the folder that contains `bw/`
  and `studio/`). On the machine used to verify this guide it was
  `C:/tibco/bw6/6.13`.
- About 30–45 minutes, including the Studio walkthrough.

Set `BW_HOME` once per terminal:

```powershell
# Windows PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Git Bash (Windows) and macOS/Linux
export BW_HOME="C:/tibco/bw6/6.13"   # your TIBCO installation
```

On macOS/Linux use your own path instead, for example
`export BW_HOME=/path/to/tibco_home/bw6/6.12`.

The commands below are run from the repository root. If you installed the
`palettekit` command, use `palettekit ...`; from a checkout,
`python -m palettekit.cli ...` runs the same code (that is the form used to
verify this guide). Substituting the command name does not change the output.

## The files in this example

```text
multi-sr-demo/
  palette.yaml     the descriptor — the only design file you edit (you edit it)
  logic/
    SendMessageSynchronousActivity.java    sender logic (you edit it)
    ReceiveMessageEventSource.java         starter logic (you edit it)
  README.md        this guide (you read it)
  build/           output of generate/build — generated, safe to delete/recreate
```

`palette.yaml` and `logic/` are yours. Everything under `build/` is generated
and is rewritten on every run.

## Step 1 - Understand the descriptor

Open [`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-sr-demo/palette.yaml).
It is short (46 lines), so read it top to bottom.

First the palette identity:

```yaml
palette:
  name: MessagingDemo
  displayName: Messaging Demo
  package: com.example.bw.messaging
  namespace: http://ns.example.com/bw/messaging
  version: 1.0.0
  provider: Example
```

- `name` — machine name. It drives activity IDs (`bw.messagingdemo.sendmessage`)
  and bundle segments.
- `displayName` — the drawer label you will see in Studio's palette view:
  **Messaging Demo**.
- `package` — Java package and Eclipse bundle prefix for everything generated.
- `namespace` — the schema namespace of the generated activity XSDs.
- `version` and `provider` — bundle version (a build timestamp is appended)
  and the vendor shown in Studio/p2 metadata.

Next, the two shared resources:

```yaml
sharedResources:
  - name: ClientConnection
    displayName: Client Connection
    fields:
      - { name: host, type: string, label: Host, default: localhost, section: Connection }
      - { name: port, type: int, label: Port, default: "5672", section: Connection }
      - { name: username, type: string, label: Username, default: "", optional: true, section: Authentication }
      - { name: password, type: password, label: Password, default: "", optional: true, section: Authentication }
```

`name` is the type name other entries refer to (`resource: ClientConnection`);
`displayName` becomes the shared-resource editor's title (**Client
Connection**). Each field becomes one labelled control in that editor:
`section` groups fields under a heading (**Connection**, **Authentication**),
`type: password` renders a masked password box, `optional: true` means the
value may be left empty, and `default` seeds a new instance. In Studio a
user creates an instance of this type in a BW project — a file in the project
holding values such as `host=broker.example.com` — and edits it through that
editor. The password value is stored separately by Studio and arrives
*decrypted* in runtime code (see Step 4).

The second resource adds the two ideas this example exists for:

```yaml
  - name: ListenerConnection
    displayName: Listener Connection
    fields:
      - { name: host, type: string, label: Host, default: 0.0.0.0, section: Connection }
      - { name: port, type: int, label: Port, default: "8080", section: Connection }
      - { name: useSsl, type: boolean, label: Use SSL, default: "false", section: SSL/TLS }
      - { name: sslClient, type: string, label: SSL Client, optional: true, section: SSL/TLS,
          resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration",
          resourceFileExtension: sslClientResource,
          visibleWhen: { field: useSsl, equals: "true" } }
```

- `useSsl` is a checkbox. `visibleWhen: { field: useSsl, equals: "true" }` on
  `sslClient` means the SSL Client field is shown only while the box is
  ticked.
- `sslClient` does not hold free text. `resourceType` is the QName of BW's
  built-in SSL Client shared resource and `resourceFileExtension` is the file
  extension the picker filters on (`.sslClientResource` files), so Studio
  shows its native resource picker instead of a text box. At runtime your
  code gets the picked BW object through a generated `getSslClientReference()`
  (see Step 4).

Then the activities:

```yaml
activities:
  - name: SendMessage
    kind: sync
    resource: ClientConnection
    properties:
      - { name: clientConnection, label: Client Connection, moduleProperty: true, resource: ClientConnection }
      - { name: destination, label: Destination, default: "" }
    input:
      - { name: payload, type: string }
    output:
      - { name: status, type: string }

  - name: ReceiveMessage
    kind: starter
    resource: ListenerConnection
    properties:
      - { name: listenerConnection, label: Listener Connection, moduleProperty: true, resource: ListenerConnection }
      - { name: destination, label: Destination, default: "" }
    output:
      - { name: payload, type: string }
```

Reading this as a Studio user:

- `SendMessage` is a normal step in a process (`kind: sync`). It takes one
  input, `payload`, and returns one output, `status`. There is no `fault:`
  list, so any exception your logic throws becomes a plain activity fault
  carrying its message.
- `ReceiveMessage` is a **starter**: an event source that *starts* a process.
  It has no input (a starter has no Input tab) and no one calls it — it emits
  events, here one `payload` string per event.
- `resource: ClientConnection` on the activity binds it to that resource
  *type*. The matching property (`clientConnection`, with
  `resource: ClientConnection`) is the picker in the activity's General tab
  where the user chooses which configured *instance* to use.
  `moduleProperty: true` adds BW's module-property chooser next to the field,
  so the choice can be driven by a module property instead of typed per
  activity.
- `destination` is a plain text property with an empty default, shown in the
  General tab under both activities.

A few BW words used above: a **palette** is the installable plugin Studio
shows as a drawer; an **activity** is one draggable step; a **process** is the
flow you draw with activities; a **module property** is a named setting on a
BW module that fields can be bound to; an **application** is the deployable
unit containing modules and processes.

## Step 2 - Validate and plan

```bash
python -m palettekit.cli validate -d examples/multi-sr-demo/palette.yaml
python -m palettekit.cli plan -d examples/multi-sr-demo/palette.yaml
```

Real output (captured in a temporary copy of the example, so no `logic/`
stubs were written into the repository):

```console
[palettekit] VALID: MessagingDemo 1.0.0 (2 activities, 2 shared resources)
```

```console
Messaging Demo 1.0.0
  package   com.example.bw.messaging
  namespace http://ns.example.com/bw/messaging
  provider  Example

Activities (2):
  SendMessage        sync     schema=inline   resource=ClientConnection in=1  out=1  fault=0
  ReceiveMessage     starter  schema=inline   resource=ListenerConnection in=0  out=1  fault=0

Shared resources (2):
  ClientConnection   Client Connection (4 fields)
  ListenerConnection Listener Connection (4 fields)

Generated bundles:
  design / model / runtime plugins + features (6 projects per activity, 12 total)
```

Count the projects: 6 per activity (design/model/runtime plug-ins, each with
its feature) and the same 6 per shared resource, so this one small palette
assembles 24 Eclipse projects. `plan` is the fastest way to confirm a
descriptor change did what you expected before generating anything.

## Step 3 - Generate

```bash
python -m palettekit.cli generate -d examples/multi-sr-demo/palette.yaml -o build
```

Real output, trimmed:

```console
[palettekit] generated 2 shared resource(s) (12 projects)
[palettekit] generated Studio help bundle com.example.bw.messaging.palette.messagingdemo.help
[palettekit] projects rendered at <workdir>/build/workspace
```

`generate` renders the Eclipse projects under `build/workspace/` — one
`...sharedresource.clientconnection.{model,design,runtime}` set,
one `...sharedresource.listenerconnection.*` set, one
`...palette.messagingdemo.*.sendmessage` set and one `...receivemessage` set,
each with feature projects. It also copies your two `logic/` files into the
runtime projects (fixing their `package` lines for the per-activity
sub-packages) and writes the activity XSDs. If a `logic/` file were missing,
`generate` would create a stub there and say so; it never overwrites a file
you own.

## Step 4 - Write the activity logic

Open
[`logic/SendMessageSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-sr-demo/logic/SendMessageSynchronousActivity.java).
This file is already a working demo implementation (it was a TODO stub when
the example was first written). Walk through the parts that matter:

```java
@Property
public SendMessage activityConfig;

/** The shared resource picked in the Client Connection property; injected by BW. */
@Property(name = "ClientConnection")
public ClientConnectionResource clientConnection;
```

- `activityConfig` holds the activity's own General-tab properties
  (`getDestination()`, `getClientConnection()` — note the latter returns the
  *name* of the picked resource as a string, not the resource object).
- `clientConnection` is the injected shared resource: the object the
  generated `ClientConnectionResourceFactory` built from the user's configured
  instance. BW fills this field because the activity declared
  `resource: ClientConnection` and a property named `clientConnection` bound
  to it; the `@Property(name = ...)` value starts with an upper-case letter,
  matching the property name. Generated getters, one per field:
  `getHost()`, `getPort()`, `getUsername()`, `getPassword()` (already
  decrypted). The interface lives in the generated runtime bundle
  (`ClientConnectionResource.java`); you never write it.

The method body follows three rules that keep a newcomer out of trouble:

1. **Check the resource is bound.** `clientConnection == null` means the
   user never picked an instance (or the code runs outside the engine, as in
   unit tests). The demo throws `IllegalStateException` with a message naming
   the fix.
2. **Check what you depend on.** Empty `destination` or empty `payload`
   throws `IllegalArgumentException`. Any exception from `execute` becomes an
   activity fault in the process.
3. **Never leak the password.** The status string reports host, port and
   username — never `getPassword()`. The debug log line does the same.

```java
output.setStatus("queued:" + destination + ":len=" + input.getPayload().length()
        + " via " + clientConnection.getHost() + ":" + clientConnection.getPort()
        + " as " + clientConnection.getUsername());
```

`status` is a required output field: leaving it unset faults at runtime with
"Required output field 'status' is not set", so always set every required
output. `processContext()` (used for the log line) returns the current job's
process context inside an engine execution and `null` outside one — the demo
null-checks it before logging the job id.

Now the starter,
[`logic/ReceiveMessageEventSource.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-sr-demo/logic/ReceiveMessageEventSource.java).
It extends the generated `ReceiveMessageActivityBase`, which owns the BW
lifecycle (`init`/`start`/`stop`/`destroy` are final there) and exposes one
hook to implement:

```java
@Override
protected void onStart() {
    if (listenerConnection == null) { throw new IllegalStateException(...); }
    final ReceiveMessageOutput event = new ReceiveMessageOutput();
    event.setPayload("listening on " + listenerConnection.getHost() + ":"
            + listenerConnection.getPort() + " ... ssl=" + listenerConnection.getUseSsl() + " ...");
    emit(event);
}
```

`emit(event)` encodes the typed output and starts one process instance with
it. This demo emits exactly one event when the starter starts. That is the
simplification to replace: a real connector opens the listener named by the
shared resource (in `onStart`, or `onInit` for setup), then loops while
`isStarted()` is true and calls `emit` once per incoming message. The payload
string also shows how the SSL fields read at runtime: `getUseSsl()` is the
checkbox, `getSslClient()` is the *name* of the picked SSL Client, and
`getSslClientReference()` returns BW's `ResourceReference` for it (or `null`
while unbound) — from that you reach BW's own SSL Client object with
`getResource()`.

If a shared resource must share state between activities (an HTTP client, a
token cache), use `resource.getSharedState()` — a `ConcurrentMap` on the
resource instance. Do not use `static` fields: every activity runs in its own
bundle, so statics are *not* shared between activities.

## Step 5 - Build

```bash
python -m palettekit.cli build -d examples/multi-sr-demo/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed to the informative lines (the full log lists every jar
and feature):

```console
[palettekit] rendering Messaging Demo 1.0.0
[palettekit] generated 2 shared resource(s) (12 projects)
[palettekit] workspace verification passed
[palettekit] EMF codegen com.example.bw.messaging.sharedresource.clientconnection.model (a24c31ed476fbf51)
[palettekit] EMF codegen com.example.bw.messaging.palette.messagingdemo.model.sendmessage (810ac99b1aa80d18)
[palettekit] javac com.example.bw.messaging.sharedresource.listenerconnection.runtime (3 files)
[palettekit] javac com.example.bw.messaging.palette.messagingdemo.runtime.receivemessage (12 files)
[palettekit] javac com.example.bw.messaging.palette.messagingdemo.runtime.sendmessage (13 files)
[palettekit] publishing p2 repository
  Generation completed with success [5 seconds].
[palettekit] demo archive <workdir>/build/dist/MessagingDemo-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`build` renders again, runs EMF code generation for the model bundles,
compiles everything — including your two `logic/` files — jars the bundles,
publishes a p2 repository, writes the generated HTML documentation, and
assembles the installable palette under `build/dist/palette/1.0.0/` plus a
shareable `MessagingDemo-1.0.0.zip`. `--no-install` stops there: nothing is
copied into your BW installation. The compile steps are the safety net for
Step 4 — a typo in `logic/` fails here, with the file and line named, not in
Studio later.

## Step 6 - Install

> The install step was **not run by the author of this guide** (Studio was in
> use on the verification machine). It is documented here from
> [running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/);
> run it when you are ready to see the palette in Studio.

```bash
python -m palettekit.cli install -d examples/multi-sr-demo/palette.yaml -o build --bw-home "$BW_HOME"
```

**Close Business Studio first.** Install copies the palette into
`$BW_HOME/bw/palettes/messagingdemo/1.0.0`, writes the `.link` file BW reads
at startup, and p2-installs the design bundles into Studio. Restart Studio
afterwards. Success is quiet apart from the assembled palette path; verify by
opening Studio and expanding the **Messaging Demo** drawer in the palette
view — you should see `SendMessage` and `ReceiveMessage` — and by finding
**Client Connection** and **Listener Connection** among the shared-resource
types you can create in a BW project.

## Step 7 - Use it in BusinessWorks Studio

> The Studio clicks below were **not verified by the author of this guide**.
> They describe the standard BW Studio flow as documented in
> [the tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/)
> and [running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/);
> menu wording follows those pages.

1. Create (or open) a BW module and application in Studio.
2. Create two shared resources in the project: one **Client Connection**
   (set Host `localhost`, accept Port `5672`) and one
   **Listener Connection** (accept the defaults). Open the Listener
   Connection editor and tick **Use SSL**: the **SSL Client** picker appears;
   untick it and the field disappears. That is `visibleWhen` at work.
3. Open a process. Drag **ReceiveMessage** from the **Messaging Demo** drawer
   — it is a starter, so it starts the process and has no Input tab. In its
   General tab pick your Listener Connection instance and set a Destination.
4. Drag **SendMessage** after it. Pick your Client Connection instance, set
   Destination `orders`, then map a string such as `"hello"` to the `payload`
   input in the Input tab.
5. Run: right-click the `.application` project and choose **Run As > BW
   Application** (or **Debug As**). The starter emits one event, so one
   process instance runs; `SendMessage` returns
   `status = queued:orders:len=5 via localhost:5672 as <username>`.

Known gotcha: after installing a *new* palette (or a new version), a run can
report a missing bundle error such as `Missing Constraint: Require-Capability
com.tibco.bw.palette`. If that happens, delete the old BWApplication run
configuration — **Run > Run Configurations**, delete the existing
BWApplication entry for this application — then create/run it again so Studio
regenerates it against the new palette.

## Step 8 - Generate and run a demo application (optional)

This example ships no `demo.appDir`, so there is no bundled BW application to
run. `palettekit test --generate-demo` can create a small demo application
with BW's headless designer (a Timer starter plus `SendMessage`, since
`ReceiveMessage` is itself a starter the generator would use as the process
starter) — see
[generating the demo application](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).
It needs the palette installed first, and it was **not run by the author of
this guide**: it writes into your BW/Studio installation. The command, for
reference:

```bash
python -m palettekit.cli test -d examples/multi-sr-demo/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

Expect it to create the module, `.application` project and main process under
`build/demo-bwapp/` and validate them; no `.bwt` test is created.

## Try it yourself

1. **Add a field.** Add `- { name: timeoutMs, type: int, label: Timeout
   (ms), default: "5000", section: Connection }` to `ClientConnection`.
   Re-run `validate`, `plan` (now "5 fields"), `generate`, `build`. The
   generated `ClientConnectionResource` gains `getTimeoutMs()`.
2. **Make the SSL field required when on.** Change `sslClient` to
   `optional: false` and try to validate with `useSsl` defaulting to
   `"false"` — then think about whether `requiredWhen` fits better than
   changing `optional`. Rebuild and open the editor plan output.
3. **Add a fault.** Add `fault: [{ name: reason, type: string }]` to
   `SendMessage`, rebuild, and modify `execute` to fill and throw the typed
   fault for an empty payload instead of `IllegalArgumentException`. The
   process error branch can then read `$_error_SendMessage//reason`.
4. **Rename the drawer.** Change `displayName` to `Orders Messaging`,
   rebuild, reinstall, restart Studio: the drawer label changes;
   `name: MessagingDemo` (and therefore bundle IDs) does not.
5. **Two instances, one activity.** In Studio create a second Client
   Connection pointing at a different port, bind one activity instance to
   each, and run: the `status` output shows which host:port each used,
   proving the values come from the picked instance, not the descriptor
   defaults.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `No Client Connection shared resource is selected...` fault | The activity's Client Connection property was never picked, or logic runs outside the engine | Pick a configured Client Connection instance in the General tab; in unit tests, set the field yourself |
| `Required output field 'status' is not set` | `execute` returned without setting `status` (the old TODO stub returned an empty output) | Always `output.setStatus(...)` before returning |
| SSL Client field "missing" in the editor | `visibleWhen` hides it while **Use SSL** is unticked | Tick **Use SSL**; the comparison is against the string `"true"` |
| Palette drawer or shared-resource types do not appear after install | Studio was open during install, or not restarted | Close Studio, install, restart Studio |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration from before the new palette install | **Run > Run Configurations**: delete the old BWApplication configuration, then run again |
| `getClientConnection()` returns empty/garbage | It returns the picked instance's *name* (a string property), not the resource object | Use the injected `clientConnection` field for host/port/credentials |
| `javac` errors in `logic/` during build | The copied build file's package/sub-package differs from the flat `logic/` package | Leave the `package` line as generated stubs write it; the build rewrites it for the per-activity bundle |
| `BW_HOME` not found / build "needs BW" | `BW_HOME` unset in this terminal, or `--bw-home` omitted | Set `BW_HOME` (Step "Before you start") or pass `--bw-home "$BW_HOME"` |

## Next steps

- [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
  — the same shared resources, but loaded from separate files with `ref:`.
- [SR Template Packs](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sr-packs/)
  — ready-made shared-resource fragments (HTTP, OAuth2, JDBC, …) to pull into
  a descriptor.
- [GraphQL Connector](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/graphql-connector/)
  — one shared resource with 33 fields driving four activities, including
  SSL Client and Identity Provider references.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/)
  and
  [writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/)
  for every key behind this page.
