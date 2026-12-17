# Multi-file Descriptor - splitting a large descriptor with `ref:`

In this example the palette descriptor is not one big file. The main
`palette.yaml` is a short manifest - palette identity plus a list of
references - and each activity and shared resource lives in its own small
YAML file, loaded with `ref:`. One referenced file even lives in a
different example's folder. You build the **File Split** palette: a
**CallApi** activity that calls an HTTP endpoint through a shared
connection, and **PollEvents**, a starter that emits an event a process
will act on.

The descriptor content is the same kind you have already seen in
[Demo Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/demo-tools/).
What is new is *where the pieces live*, and how a shared resource gets
bound to an activity and injected into its logic.

## Use case

A palette grows: soon it has a dozen activities and three shared
resources, and `palette.yaml` becomes a thousand-line file that every
change conflicts on. One team owns the HTTP activities, another owns the
event starter, and a third maintains the standard OAuth2 client
configuration that every palette in the company reuses.

Splitting the descriptor lets each piece live in its own file: the
OAuth2 client definition is written once, in a shared folder, and every
palette pulls it in with one `ref:` line. The manifest stays readable -
palette identity, then the list of what the palette contains - and a
reviewer can see exactly which activity or resource a change touches.

## What you will learn

- Composition with `ref:` for activities and shared resources, resolved
  relative to the descriptor's folder -
  [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/)
  (a `ref:` entry loads the referenced file instead of an inline block)
- The two fragment shapes: a plain activity mapping, and one wrapped in
  an `activity:` key -
  [Concepts, descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/#descriptor)
- Shared resources: fields with types, defaults and sections, and how an
  activity binds one with `resource:` -
  [Descriptor reference, shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
  and [shared-resource field keys](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#shared-resource-field-keys)
- A starter activity (event source) with no input, emitting events -
  [Descriptor reference, kinds](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#kinds)
  and [Concepts, starter](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/#starter)
- How a bound shared resource reaches your Java logic as an injected
  typed object - [Writing activity logic, using a shared resource](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#using-a-shared-resource)
- Reusing another example's fragment through a cross-folder `ref:` -
  [SR Template Packs](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sr-packs/)

## Before you start

You need:

- **TIBCO BusinessWorks 6.12 or 6.13** with Business Studio. This guide's
  commands were run against BW 6.13.
- **Python 3.10 or newer** (run here with Python 3.12). `build` uses the
  JDK bundled with BW.
- A checkout of this repository. This matters more than usual: one
  `ref:` points *outside* this example's folder
  (`../sr-packs/sharedresources/oauth2-client.yaml`), so copy the whole
  `examples/` tree - or at least both `multifile-descriptor/` and
  `sr-packs/` side by side - if you work away from the checkout.

Set `BW_HOME` to the folder that contains `bw/<version>` and `studio/`:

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

In PowerShell use `.\bin\palettekit.cmd ...`; in Git Bash and on
macOS/Linux use `./bin/palettekit ...` as below. In descriptor `ref:`
paths always use forward slashes - YAML treats backslashes as escapes.

Allow about **25 minutes**.

## The files in this example

```text
examples/multifile-descriptor/
  palette.yaml                       manifest: palette identity + refs - you edit this
  activities/
    call-api.yaml                    plain activity fragment (CallApi) - you edit this
    poll-events.yaml                 activity wrapped in `activity:` (PollEvents) - you edit this
  sharedresources/
    http-connection.yaml             HTTPConnection shared resource - you edit this
  logic/
    CallApiSynchronousActivity.java  CallApi's logic - you edit this
    PollEventsEventSource.java       PollEvents' logic - you edit this
  README.md                          this guide
examples/sr-packs/
  sharedresources/
    oauth2-client.yaml               OAuth2Client shared resource, owned by the
                                     sr-packs example and referenced from here - read-only for this guide
```

The cross-folder reference is deliberate: it proves a `ref:` is just a
path relative to the manifest, not confined to the example folder. The
price is the copying caveat in *Before you start*.

## Step 1 - Understand the descriptor

Three layers: the manifest, the activity fragments, the shared-resource
fragments.

### The manifest

[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/palette.yaml)
in full - it is short enough to read whole:

```yaml
schemaVersion: 1

palette:
  name: FileSplit
  displayName: File Split
  package: com.acme.bw.filesplit
  namespace: http://ns.acme.com/bw/palette/filesplit
  version: 1.0.0
  provider: ACME Corp

sharedResources:
  - ref: ./sharedresources/http-connection.yaml
  - ref: ../sr-packs/sharedresources/oauth2-client.yaml

activities:
  - ref: ./activities/call-api.yaml
  - ref: ./activities/poll-events.yaml
```

- `schemaVersion: 1` is the only supported descriptor version; stating it
  explicitly is good practice in a manifest.
- `palette:` is identical in spirit to Demo Tools: `name: FileSplit`
  gives type ids like `bw.filesplit.callapi`, `displayName: File Split`
  is the Studio drawer label, `package`/`namespace` drive Java packages
  and XML namespaces.
- Each list entry is a `ref:` instead of an inline mapping. Paths
  resolve **relative to this file's directory** - so
  `./sharedresources/http-connection.yaml` is next to the manifest, and
  `../sr-packs/...` climbs one level into the sibling example. Inline
  entries and `ref:` entries can be mixed in one list.
- There is no `demo:` block: this palette ships no bundled application
  (see Step 8 for generating one on demand).

### The activities

[`activities/call-api.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/activities/call-api.yaml)
is a *plain fragment*: the file content is the activity mapping itself.

```yaml
name: CallApi
description: Calls an HTTP endpoint through the shared HTTP connection.
kind: sync
schema: inline
resource: HTTPConnection
properties:
  - { name: httpConnection, label: HTTP Connection, moduleProperty: true }
  - { name: path, label: Path, default: "/orders" }
  - { name: method, label: Method, default: GET, enum: [GET, POST, PUT, DELETE] }
input:
  - { name: requestBody, type: string, optional: true }
output:
  - { name: statusCode, type: int }
  - { name: responseBody, type: string }
fault:
  - { name: errorCode, type: string, optional: true }
  - { name: errorMessage, type: string, optional: true }
```

Read it as one activity definition:

- `resource: HTTPConnection` binds the shared resource declared in the
  manifest. In Studio the activity's General tab gains a picker for the
  configured HTTP Connection instance (`httpConnection` property), and
  at run time that instance is injected into the logic (Step 4).
- `path` and `method` are ordinary General-tab properties. `method` is
  an `enum`, so Studio shows a read-only dropdown of the four verbs.
- Input/output/fault are the usual field lists: an optional request
  body in, `statusCode` + `responseBody` out, and a two-field fault the
  logic throws when the call cannot be made at all.

[`activities/poll-events.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/activities/poll-events.yaml)
shows the *wrapped* fragment shape - the whole activity sits under an
`activity:` key, which the loader unwraps (handy when the file is also
readable as a standalone document):

```yaml
activity:
  name: PollEvents
  description: Starter that polls for events using the shared OAuth2 client.
  kind: starter
  schema: inline
  resource: OAuth2Client
  properties:
    - { name: oauth2Client, label: OAuth2 Client, moduleProperty: true }
    - { name: intervalSec, label: Poll Interval (s), type: int, default: "30", tab: advanced }
  output:
    - { name: eventId, type: string }
    - { name: payload, type: string }
    - { name: receivedAt, type: datetime }
  fault:
    - { name: errorCode, type: string, optional: true }
```

- `kind: starter` makes PollEvents an **event source**: it starts a
  process per event instead of running inside one. It therefore has *no
  input* and no Input tab in Studio; its `output` fields are the event
  payload each new process instance starts with.
- `intervalSec` is an **Advanced**-tab property (`tab: advanced`) - the
  presence of one advanced property is what makes Studio show the tab.
- A starter has no activity-fault channel (there is no calling process
  to fault back to); the declared `fault:` field documents the intended
  error code for logging/lifecycle failures. Problems in a starter
  belong in the log or in a lifecycle exception, per
  [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#a-starter-activity-event-source).

### The shared resources

A **shared resource** is a configuration object that lives in a BW
project - created once (host, credentials, timeouts), then bound to
activities by picking the configured instance. Each fragment declares
the resource's `name`, its editor `displayName`, and its `fields`.

[`sharedresources/http-connection.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/sharedresources/http-connection.yaml):

```yaml
name: HTTPConnection
displayName: HTTP Connection
fields:
  - { name: host, type: string, label: Host, default: "localhost", section: Connection }
  - { name: port, type: int, label: Port, default: "8080", section: Connection }
  - { name: basePath, type: string, label: Base Path, default: "/", section: Connection }
  - { name: useTls, type: boolean, label: Use TLS, default: "false", section: Connection }
  - { name: timeoutMs, type: int, label: Timeout (ms), default: "30000", section: Advanced }
```

`section:` groups fields in the resource editor form: four fields under
**Connection**, the timeout under **Advanced**. Defaults seed new
resource instances. The resource *values* themselves are picked when a
user creates the resource in a BW project - the palette only defines
the shape.

The second resource is borrowed from the sibling example,
[`examples/sr-packs/sharedresources/oauth2-client.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sr-packs/sharedresources/oauth2-client.yaml):

```yaml
name: OAuth2Client
displayName: OAuth2 Client
fields:
  - { name: tokenUrl, type: string, label: Token URL }
  - { name: clientId, type: string, label: Client ID }
  - { name: clientSecret, type: password, label: Client Secret }
  - { name: scope, type: string, label: Scope, optional: true }
  - { name: grantType, type: string, label: Grant Type, default: "client_credentials", enum: [client_credentials, password, refresh_token] }
```

Note `type: password` (masked editor, decrypted for the logic at run
time) and the `enum` dropdown for `grantType`. Because PollEvents
declares `resource: OAuth2Client`, its General tab offers this resource
for picking, and its logic receives the typed `OAuth2ClientResource`
object with one getter per field.

## Step 2 - Validate and plan

```bash
./bin/palettekit validate -d examples/multifile-descriptor/palette.yaml
./bin/palettekit plan -d examples/multifile-descriptor/palette.yaml
```

Real output:

```text
[palettekit] VALID: FileSplit 1.0.0 (2 activities, 2 shared resources)
File Split 1.0.0
  package   com.acme.bw.filesplit
  namespace http://ns.acme.com/bw/palette/filesplit
  provider  ACME Corp

Activities (2):
  CallApi            sync     schema=inline   resource=HTTPConnection   in=1  out=2  fault=2
  PollEvents         starter  schema=inline   resource=OAuth2Client     in=0  out=3  fault=1 advanced=1

Shared resources (2):
  HTTPConnection     HTTP Connection (5 fields)
  OAuth2Client       OAuth2 Client (5 fields)

Generated bundles:
  one design, one model and one runtime plugin, plus one design and one model feature (5 Eclipse projects)

Per activity:
  CallApi: signature, palette entry, SCR component, SyncActivity
  PollEvents: signature, palette entry, SCR component, EventSource

Shared resources:
  - HTTPConnection: HTTP Connection (5 fields) [model/design/runtime bundles + design and model features]
  - OAuth2Client: OAuth2 Client (5 fields) [model/design/runtime bundles + design and model features]
```

The plan proves composition worked before you generate anything: both
referenced activities appear (CallApi with its resource binding, the
PollEvents starter with `in=0` and one advanced property), and both
shared resources - including the cross-folder OAuth2Client - are
resolved with their five fields each. The generator will produce 8
palette projects plus 12 shared-resource projects.

## Step 3 - Generate

```bash
./bin/palettekit generate -d examples/multifile-descriptor/palette.yaml -o build
```

Real output:

```text
[palettekit] generated 2 shared resource(s) (10 projects)
[palettekit] generated Studio help bundle com.acme.bw.filesplit.palette.filesplit.help
[palettekit] projects rendered at <workdir>/build/workspace
```

Under `build/workspace/` there is one design bundle holding each activity's
package (`...design.callapi`, `...design.pollevents`), one shared model bundle and
one shared runtime bundle for the palette, and one bundle set per shared
resource (`...sharedresource.httpconnection.*`,
`...sharedresource.oauth2client.*`) - the loader has merged every
fragment into one palette model, so downstream generation cannot tell
(and does not care) whether a piece arrived inline or via `ref:`.

Yours versus generated: the manifest, the fragments under `activities/`
and `sharedresources/`, and both files under `logic/` are yours and are
never overwritten. The OAuth2 fragment is owned by the `sr-packs`
example - edit it there if your whole palette family should change, or
copy it into this example (and repoint the `ref:`) if it should not.
Everything under `build/` is generated.

One consequence worth knowing: when you *rename* a fragment file, update
its `ref:` line in the manifest in the same commit - the loader follows
the path you wrote, nothing else.

## Step 4 - Write the activity logic

Both logic files are complete implementations. The new idea here is the
**injected shared resource**: alongside `activityConfig`, each activity
declares a typed field for the resource instance picked in its General
tab, and BW injects it before `execute()`/`onStart()` runs.

[`CallApiSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/logic/CallApiSynchronousActivity.java)
first declares the injection:

```java
@Property
public CallApi activityConfig;

/** The shared resource picked in this activity's resource property; injected by BW. */
@Property(name = "HttpConnection")
public HTTPConnectionResource httpConnection;
```

`HTTPConnectionResource` is the generated runtime interface for the
resource: `getHost()`, `getPort()`, `getBasePath()`, `getUseTls()`,
`getTimeoutMs()` - one getter per declared field, values already
resolved from the configured instance. If no instance is bound (the
process author never created/picked one), the field is `null` and the
logic faults with an actionable message saying so. With a resource bound,
`execute()` builds the URL from resource + Path property, performs the
call with plain JDK `HttpURLConnection`, and returns whatever status and
body came back - a non-2xx answer is *output*, not a fault, because the
process decides what `404` means for its flow:

```java
connection.setRequestMethod(method);
connection.setConnectTimeout(httpConnection.getTimeoutMs());
connection.setReadTimeout(httpConnection.getTimeoutMs());
...
final int status = connection.getResponseCode();
output.setStatusCode(status);
output.setResponseBody(stream == null ? "" : readAll(stream));
```

Only a call that cannot be made at all (connection refused, timeout)
raises the typed fault built from the descriptor's fault schema:

```java
final CallApiFault fault = new CallApiFault();
fault.setErrorCode("HTTP_ERROR");
fault.setErrorMessage("Call to " + url + " failed: " + e.getMessage());
throw new CallApiFaultException(fault.getErrorCode(), fault.getErrorMessage(), fault, e);
```

[`PollEventsEventSource.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multifile-descriptor/logic/PollEventsEventSource.java)
is a starter, so its shape differs in the ways that matter:

```java
public class PollEventsEventSource<N> extends PollEventsActivityBase<N> {

    @Property
    public PollEvents activityConfig;

    @Property(name = "Oauth2Client")
    public OAuth2ClientResource oauth2Client;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        final PollEventsOutput output = new PollEventsOutput();
        output.setEventId("sample-1");
        output.setPayload("{}");
        output.setReceivedAt(OffsetDateTime.now().toString());
        emit(output);   // start one process instance with this event
    }
}
```

The generated base owns the BW lifecycle (`init`/`start`/`stop`/
`destroy` are final); you implement `onStart()` and call `emit(...)` per
event - each call encodes the typed output bean and starts one process
instance with it as its payload. Being honest about scope: this teaching
implementation emits **one sample event** when the starter starts, so
the wiring (resource editor, binding, event delivery) can be verified
end to end. A production version replaces the body of `onStart()` with a
polling loop: while `isStarted()`, fetch new events using the bound
`oauth2Client` (token URL, client id/secret), `emit(...)` each one, then
sleep for the Poll Interval property (`activityConfig.getIntervalSec()`,
the **Advanced**-tab field from Step 1). The file's header comment
states exactly this boundary.

Neither class needs `processContext()`: CallApi's generated base offers
it (sync activity), but the logic does not use job identity; a starter
runs before any process instance exists, so its base has no
`processContext()` at all - the event-source context is available
instead, as documented in
[Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#the-process-context-sync-and-async-activities).

## Step 5 - Build

```bash
./bin/palettekit build -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed:

```text
[palettekit] rendering File Split 1.0.0
[palettekit] generated 2 shared resource(s) (10 projects)
[palettekit] generated Studio help bundle com.acme.bw.filesplit.palette.filesplit.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.filesplit.palette.filesplit.model (filesplit.activity.callapi.genmodel, cached ...)
[palettekit] EMF codegen com.acme.bw.filesplit.sharedresource.httpconnection.model (cached ...)
[palettekit] javac com.acme.bw.filesplit.sharedresource.httpconnection.runtime (3 files)
[palettekit] javac com.acme.bw.filesplit.palette.filesplit.model (22 files)
[palettekit] javac com.acme.bw.filesplit.palette.filesplit.runtime (27 files)
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [4 seconds].
[palettekit] demo archive .../build/dist/FileSplit-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at .../build/dist/palette/1.0.0
```

The build compiles the shared-resource bundles first (CallApi's logic
compiles against `HTTPConnectionResource`), then both activity bundle
sets, and assembles one palette. `--no-install` leaves your BW
installation untouched; results are in `build/dist/`, with the shareable
`FileSplit-1.0.0.zip` beside the assembled palette.

## Step 6 - Install

Close Business Studio first, then install, then restart Studio:

```bash
./bin/palettekit install -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME"
```

After a successful install you are reminded to restart Business Studio,
and to delete any existing Studio BWApplication run configuration (Run >
Run Configurations) before the next run - an old configuration keeps its
old bundle list and can fail with `Missing Constraint:
Require-Capability com.tibco.bw.palette`.

Verify: restart Studio, open the Palette view, expand **File Split** -
`CallApi` and `PollEvents` are there. The two shared resources appear in
the shared-resource category as **HTTP Connection** and **OAuth2
Client**.

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards.

## Step 7 - Use it in BusinessWorks Studio

This palette has no bundled demo application, so you create the pieces in
Studio.

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio after Step 6, and confirm the **File Split**
   drawer and the two shared-resource types exist.
2. Create a BW module and a `.application` project, and a process in the
   module. Place **PollEvents** as the process starter (starters start
   instances, so it goes where a Timer would go).
3. Create the shared resources in the BW project first: *Shared
   Resources -> New*, pick **HTTP Connection**, fill in Host `localhost`,
   Port `8080`, Base Path `/`, leave Use TLS off; create an **OAuth2
   Client** instance with a token URL, client id and secret for your
   environment (the shipped PollEvents logic reads the binding but emits
   a sample event without calling the token endpoint).
4. Select PollEvents: in its General tab pick the OAuth2 Client instance
   you just created. Its Advanced tab shows **Poll Interval (s)**.
   PollEvents has no Input tab - as a starter, its output
   (`eventId`, `payload`, `receivedAt`) is what each started process
   instance receives.
5. Drag **CallApi** into the process after the starter and link it. In
   its General tab pick the HTTP Connection instance; leave **Path** at
   `/orders` and **Method** at `GET`. Map a request body only if your
   endpoint needs one.
6. Run: right-click the `.application` project, **Run As > BW
   Application** (or **Debug As**). PollEvents emits its sample event and
   starts the process; CallApi runs against `http://localhost:8080/orders`.
   If nothing listens there, CallApi faults with `HTTP_ERROR` carrying
   the connection failure - that fault *is* the expected result until you
   point the HTTP Connection at a real endpoint (for example a local
   stub server), after which `statusCode`/`responseBody` show the
   response.
7. To see the composition benefit: change `host`/`port` in the HTTP
   Connection *resource instance* (not the activity) and re-run - every
   CallApi in every process using that instance follows, with no
   descriptor edit and no rebuild.

Known gotcha: after installing a new palette version, a run can fail
with `Missing Constraint: Require-Capability com.tibco.bw.palette`.
Delete the old BWApplication run configuration (Run > Run
Configurations) and run again.

## Step 8 - Generate and run a demo application (optional)

The manifest declares no `demo.appDir`; use `--generate-demo` to create
one on demand. It drives BW's headless designer to build a module,
`.application` project and a main process (Timer starter + the sync
activity, with sample property values and simple input mappings), then
validates it. The palette must already be installed (Step 6):

```bash
./bin/palettekit test -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

Generated projects land in `build/demo-bwapp/` (override with
`--demo-dir`; `--force` replaces an existing folder; a failed run leaves
an existing demo untouched). No `.bwt` test is created, and shared
resources are not created for you - create and bind them as in Step 7.
See [Running and testing, Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).

This step drives BW's headless designer and has not yet been checked
against a running BusinessWorks installation.

## Try it yourself

1. **Add an output field without touching the manifest.** In
   `activities/call-api.yaml`, add `- { name: durationMs, type: int,
   optional: true }` to `output`, measure elapsed time in the logic, set
   it, then re-run `validate` and `generate`. The change appears in the
   generated XSD and typed bean; `palette.yaml` is untouched - this is
   the everyday workflow the split exists for.
2. **Inline one fragment.** Replace `- ref: ./activities/call-api.yaml`
   in the manifest with the file's content inline. Rebuild: the plan and
   output are identical, proving `ref:` and inline entries are the same
   model after loading. Then revert to keep the teaching layout.
3. **Own the borrowed resource.** Copy
   `examples/sr-packs/sharedresources/oauth2-client.yaml` into
   `sharedresources/oauth2-client.yaml` here, repoint the manifest's
   `ref:` to `./sharedresources/oauth2-client.yaml`, and delete the
   sibling copy's influence by renaming the local file once to confirm
   the loader follows the new path (validate fails loudly while the path
   is wrong - that error is the lesson).
4. **Add an advanced field to the resource.** Add
   `- { name: connectTimeoutMs, type: int, default: "5000", section:
   Advanced }` to `http-connection.yaml`. Rebuild, reinstall, create a
   new HTTP Connection: the field joins the Advanced section of the
   editor, and `httpConnection.getConnectTimeoutMs()` is available in
   CallApi's logic.
5. **Make PollEvents poll for real (sketch).** In
   `logic/PollEventsEventSource.java`, replace the one-shot emit with a
   loop bounded by `isStarted()`: emit a sample event with a
   monotonically increasing id, sleep `intervalSec` seconds (read via
   `activityConfig.getIntervalSec()`), repeat. Rebuild, reinstall, run:
   process instances now arrive at the interval you set in the Advanced
   tab. (Stopping the application ends the loop via `onStop()` - keep
   the loop interruptible.)

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ... No such file or directory` naming a `.yaml` path | A `ref:` points at a missing file - classically because `multifile-descriptor/` was copied without its sibling `sr-packs/` | Keep the `examples/` layout (both folders side by side), fix the `ref:` path, or copy `oauth2-client.yaml` in and repoint the ref (Try it yourself, exercise 3) |
| `validate` fails on a fragment you did not touch | YAML error in the fragment (indentation, backslash in a path) | The message names the fragment file and line; `ref:` paths must use forward slashes |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` on `build` | `BW_HOME` unset in this shell | Set it (see *Before you start*) or pass `--bw-home "$BW_HOME"` |
| **File Split** drawer/resources missing after install | Studio not restarted, or installed with `--no-studio` | Restart Studio; re-run plain `palettekit install`; verify with `palettekit doctor --bw-home "$BW_HOME"` |
| Run fails with `Missing Constraint: Require-Capability com.tibco.bw.palette` | Old BWApplication run configuration survived the install | Delete it under *Run > Run Configurations*, then run again |
| CallApi faults "No HTTP Connection shared resource is bound..." | The resource instance was never created in the BW project, or never picked in CallApi's General tab | *Shared Resources -> New* -> HTTP Connection, fill it in, then pick it on the activity (Step 7) |
| CallApi faults `HTTP_ERROR` with connection refused | Correct behaviour with the default `localhost:8080` when nothing listens there | Point the HTTP Connection resource instance at a real (or stub) endpoint; a non-2xx reply returns as `statusCode` output instead of faulting |
| PollEvents has no Input tab | By design: a starter is an event source, its `output` is the event payload | Map nothing into it; read `eventId`/`payload`/`receivedAt` in the started process |
| You renamed `activities/call-api.yaml` and now validate fails | The manifest's `ref:` still names the old path | Update the `ref:` in `palette.yaml` in the same change |

## Next steps

- [SR Template Packs](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/sr-packs/)
  - the example that owns the OAuth2 fragment this palette borrows, and
  more reusable resource fragments.
- [Multi Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-tools/)
  - several activities in one single-file descriptor, for comparison.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/)
  - `ref:` composition, shared-resource fields, and every activity key.
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/)
  - starters in depth: `onStart`, `emit`, lifecycle hooks, and
  `isStarted()`.
