# GraphQL Connector

You will build a realistic connector palette — **GraphQL Connector** — that
lets a BusinessWorks process call a GraphQL server. One shared resource,
`GraphQL Client`, holds everything about the connection (host, TLS, five
authentication modes, retries), and four activities use it: a query, a
mutation, an asynchronous request, and a subscription starter. The GraphQL
code itself is plain Java in `logic/`; PaletteKit turns one descriptor into
the Studio palette around it. This example is *not* part of the PaletteKit
SDK — the SDK contains no GraphQL code; if it mentions GraphQL, HTTP
semantics or a product, it lives in this folder.

A **shared resource** is a reusable configuration object in a BW project
(host, credentials, timeouts) created once and bound to activities by name,
so connection settings are typed in one place. A **palette** is the
installable plugin Studio shows as a drawer of activities and shared
resources. This guide explains the architecture and the important descriptor
chunks; it deliberately does not walk through all 15 Java files line by line
— instead it shows the shape of the code and where to look for each feature.

## Use case

A retail group exposes its catalogue and orders through a GraphQL API.
Integration developers keep getting the same questions wrong: which token
endpoint for OAuth2, whether a failed mutation may be retried, how TLS trust
is configured per environment. One team builds the **GraphQL Connector**
palette once: operations creates a `GraphQL Client` shared resource per
environment (test server with basic auth over HTTP, production with OAuth2
and an SSL Client resource), and process developers just drag activities
onto a process and write the query. A process such as "fetch customer →
create order → subscribe to stock changes" then reads cleanly: GraphQLQuery,
GraphQLMutation, GraphQLSubscription.

## What you will learn

- One large shared resource (33 fields, four editor sections) driving
  several activities —
  [shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources).
- Conditional fields per authentication mode (`visibleWhen`, `enum` combos,
  password fields) —
  [conditional rules](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#conditional-rules).
- Referencing built-in BW resources — an **SSL Client** and an **Identity
  Provider** — from resource fields —
  [native BW resource references](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#native-bw-resource-references).
- `valuesFrom` filling an activity combo from a shared-resource field —
  [properties](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#properties).
- Typed faults with data (`errorCode`/`errorMessage`/`details`), sync,
  async and starter activities in one palette —
  [writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/).
- Where connector code belongs: everything product-specific under `logic/`,
  nothing GraphQL-specific in the SDK — see
  [concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/).

## Before you start

- TIBCO BusinessWorks 6 (6.12 or 6.13) and Business Studio, for `build` and
  the Studio steps. Validation, planning and generation work without BW.
- Python 3.10 or newer.
- `BW_HOME` pointing at your BW installation (the folder containing `bw/`
  and `studio/`). On the machine used to verify this guide it was
  `C:/tibco/bw6/6.13`.
- About 60–90 minutes including reading the architecture. You do not need a
  running GraphQL server for the build steps; you need one for a meaningful
  Studio run (Step 7).

```powershell
# Windows PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Git Bash (Windows) and macOS/Linux
export BW_HOME="C:/tibco/bw6/6.13"   # your TIBCO installation
```

Commands run from the repository root. If you installed the `palettekit`
command, use `palettekit ...`; from a checkout, `python -m palettekit.cli
...` is the same code (the form used to verify this guide).

## The files in this example

```text
graphql-connector/
  palette.yaml        the descriptor — one resource, four activities (you edit it)
  logic/              all GraphQL/HTTP code, plain Java (you edit it)
    GraphQLQuerySynchronousActivity.java        sync query activity
    GraphQLMutationSynchronousActivity.java     sync mutation activity
    GraphQLAsyncRequestAsynchronousActivity.java async activity
    GraphQLSubscriptionEventSource.java         subscription starter
    GraphQLOps.java       shared glue: resource → settings, judging a response
    GraphQLConfig.java    plain settings object + URL building + validation
    GraphQLTransport.java HTTP client, auth, retries, OAuth token cache
    GraphQLTls.java       SSL context from a picked BW SSL Client resource
    GraphQLIdentity.java  user/password from a picked BW Identity Provider
    GraphQLWebSocket.java graphql-transport-ws client for subscriptions
    GraphQLJson.java       small JSON parser/writer (JDK only, no library)
    GraphQLRequest.java    builds the request JSON body
    GraphQLResult.java     status + body + split data/errors/extensions
    GraphQLXml.java        reads/writes the process XML for the async activity
    GraphQLException.java  typed failures with stable error codes
  tests/
    GraphQLConnectorSelfTest.java   engine-free self test (Step 8)
  fixtures/
    GraphQLClient.graphqlclientResource   ready-made client instance (see fixtures/README.md)
    Identity1.sipResource                 ready-made Identity Provider
    README.md                             what the fixtures are
  README.md           this guide (you read it)
  build/              output of generate/build — generated, safe to delete
```

Only `palette.yaml` and `logic/` are edited by hand. `build/` is output:
Eclipse projects, model/design/runtime bundles, the p2 repository and the
assembled palette.

## Step 1 - Understand the descriptor

Open
[`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/graphql-connector/palette.yaml).
It is long (177 lines), so read it in chunks. The palette block is the usual
identity (`name: GraphQL`, drawer label **GraphQL Connector**,
`package: com.tibco.bw.palette.graphql`).

### The shared resource: connection settings in one place

```yaml
sharedResources:
  - name: GraphQLClient
    displayName: GraphQL Client
    fields:
      - { name: host, type: string, label: Host, default: "localhost", section: "Connection", tooltip: "GraphQL server host name or IP" }
      - { name: port, type: int, label: Port, default: "443", section: "Connection", tooltip: "GraphQL server port (443 for HTTPS, 80 for HTTP)" }
      - { name: endpointPath, type: string, label: GraphQL Path, default: "/graphql", section: "Connection" }
      - { name: useWebSocket, type: boolean, label: Use WebSocket For Subscriptions, default: "false", section: "Connection" }
      - { name: wsPath, type: string, label: WebSocket Path, default: "/graphql", optional: true, section: "Connection",
          visibleWhen: { field: useWebSocket, equals: true } }
```

All fields land in four editor sections — **Connection**, **SSL/TLS**,
**Authentication**, **Advanced** — in declaration order. `section` is just a
grouping label; `tooltip` becomes the hover text. `operations` (in Advanced)
is a comma-separated list offered to every activity's Operation Name combo
via `valuesFrom` (below) — one place to maintain the operation list.

### TLS, and picking a BW SSL Client resource

```yaml
      - { name: useTls, type: boolean, label: Enable SSL/TLS, default: "true", section: "SSL/TLS" }
      - name: sslClient
        type: string
        label: SSL Client
        optional: true
        section: "SSL/TLS"
        resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
        resourceFileExtension: sslClientResource
        visibleWhen: { field: useTls, equals: true }
```

`useTls` switches the scheme between HTTPS and HTTP. When it is on, the user
may instead pick a built-in BW **SSL Client** shared resource: `resourceType`
gives its QName and `resourceFileExtension` the file extension its picker
filters on (`.sslClientResource`), so Studio shows the native picker, not a
text box. A selected SSL Client wins over the plain trust-store/key-store
fields below it (those fields are the fallback for servers without one). At
runtime the generated resource exposes `getSslClientReference()`; the logic
reads BW's SSL context from it (Step 4, `GraphQLTls`).

### Authentication: five modes, each showing only its fields

```yaml
      - { name: authType, type: string, label: Authentication Type, default: "NONE",
          enum: [NONE, BASIC, BEARER_TOKEN, API_KEY, OAUTH2_CLIENT_CREDENTIALS], section: "Authentication" }
      - { name: username, type: string, label: Username, default: "", optional: true, section: "Authentication",
          visibleWhen: { field: authType, equals: BASIC } }
      - { name: bearerToken, type: password, label: Bearer Token, default: "", optional: true, section: "Authentication",
          visibleWhen: { field: authType, equals: BEARER_TOKEN } }
      - { name: oauthTokenUrl, type: string, label: OAuth Token URL, default: "", optional: true, section: "Authentication",
          visibleWhen: { field: authType, equals: OAUTH2_CLIENT_CREDENTIALS } }
```

`authType` is an `enum`, rendered as a read-only combo. Every mode-specific
field carries a `visibleWhen` rule against it, so the editor shows exactly
the fields the chosen mode needs. BASIC is the interesting case: besides the
plain username/password fields it has an `identity` field with
`resourceType` …`SubjectConfiguration`, `resourceFileExtension:
sipResource` and `resourceViewer: identity` — a BW **Identity Provider**
resource. When one is picked, its user name and password replace the plain
fields. Advanced holds default headers (a `control: keyvalue` name/value
table), `maxRetries`/`retryBackoffMs` and an optional proxy.

### The four activities

All four bind to the same resource (`resource: GraphQLClient`) and repeat a
small property set — the client picker, an Operation Name combo fed by
`valuesFrom: { resource: GraphQLClient, field: operations }`, a timeout
override spinner, and two Advanced-tab checkboxes. Differences that matter:

| Activity | Kind | Input | Output highlights | Fault |
|---|---|---|---|---|
| `GraphQLQuery` | sync | `query`, optional `variablesJson`, `operationName`, `headersJson` | `statusCode`, `dataJson`, `errorsJson`, `extensionsJson`, `responseJson` | `errorCode`, `errorMessage`, `details` |
| `GraphQLMutation` | sync | same as query | same as query | same |
| `GraphQLAsyncRequest` | async | same as query | same as query | same |
| `GraphQLSubscription` | starter | (none — it starts processes) | `eventId`, `dataJson`, `errorsJson`, `payloadJson` | `errorCode`, `errorMessage` |

Input values win over activity properties (for example `operationName` in
the input overrides the combo), and a per-call `headersJson` wins over the
resource's default headers. A **starter** has no Input tab: nobody calls it,
it emits one process instance per subscription event.

## Step 2 - Validate and plan

```bash
python -m palettekit.cli validate -d examples/graphql-connector/palette.yaml
python -m palettekit.cli plan -d examples/graphql-connector/palette.yaml
```

Real output (captured in a temporary copy):

```console
[palettekit] VALID: GraphQL 1.0.0 (4 activities, 1 shared resources)
```

```console
GraphQL Connector 1.0.0
  package   com.tibco.bw.palette.graphql
  namespace http://ns.tibco.com/bw/palette/graphql
  provider  TIBCO Community

Activities (4):
  GraphQLQuery       sync     schema=inline   resource=GraphQLClient    in=4  out=5  fault=3 advanced=2
  GraphQLMutation    sync     schema=inline   resource=GraphQLClient    in=4  out=5  fault=3 advanced=2
  GraphQLAsyncRequest async    schema=inline   resource=GraphQLClient    in=4  out=5  fault=3 advanced=2
  GraphQLSubscription starter  schema=inline   resource=GraphQLClient    in=0  out=4  fault=2 advanced=4

Shared resources (1):
  GraphQLClient      GraphQL Client (33 fields)
```

## Step 3 - Generate

```bash
python -m palettekit.cli generate -d examples/graphql-connector/palette.yaml -o build
```

Real output, trimmed:

```console
[palettekit] generated 1 shared resource(s) (6 projects)
[palettekit] generated Studio help bundle com.tibco.bw.palette.graphql.palette.graphql.help
[palettekit] projects rendered at <workdir>/build/workspace
```

`generate` renders the model/design/runtime bundles plus features for the
palette's four activities and for the `GraphQLClient` shared resource, copies
your `logic/` files into each activity's runtime bundle (fixing `package`
lines), and writes the activity XSDs. Nothing under `logic/` is ever
overwritten — those files are yours.

## Step 4 - Write the activity logic

The descriptor is only half a connector; the other half is `logic/`. You do
not need to read all 15 files end to end to understand or adapt the example.
Read them in this order:

**1. An activity is a thin shell.** Start with
[`GraphQLQuerySynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/graphql-connector/logic/GraphQLQuerySynchronousActivity.java):

```java
@Property(name = "GraphqlClient")
public GraphQLClientResource graphqlClient;   // the picked resource, injected by BW

@Override
protected GraphQLQueryOutput execute(final GraphQLQueryInput input) throws Exception {
    final GraphQLRequest request = new GraphQLRequest(input.getQuery(), input.getVariablesJson(),
            GraphQLOps.firstNonBlank(input.getOperationName(), activityConfig.getOperationName()),
            input.getHeadersJson(), GraphQLOps.toInt(activityConfig.getTimeoutMs(), 0), true);
    final GraphQLResult result = GraphQLOps.judge(
            GraphQLTransport.execute(GraphQLOps.config(graphqlClient), request),
            GraphQLOps.failOnErrors(activityConfig.getFailOnGraphQLErrors()));
    final GraphQLQueryOutput output = new GraphQLQueryOutput();
    output.setStatusCode(result.statusCode);
    output.setDataJson(GraphQLOps.dataOrNull(result));
    output.setErrorsJson(result.errorsJson);
    output.setResponseJson(result.body);
    return output;
}
```

`activityConfig` holds the activity properties; `graphqlClient` is the
shared resource the user picked, injected by BW, with one generated getter
per descriptor field (`getHost()`, `getAuthType()`, …). A failure is turned
into a *typed fault*: the catch block fills the generated
`GraphQLQueryFault` bean (`errorCode`, `errorMessage`, `details`) and throws
the generated `GraphQLQueryFaultException`, so the process error branch reads
`$_error_GraphQLQuery//errorCode`. The mutation activity is the same shell
with `idempotent = false`; the async activity runs the same transport call
on a pool thread and parks/completes the job (`job.complete` / `job.fail`)
instead of returning directly — see
[`GraphQLAsyncRequestAsynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/graphql-connector/logic/GraphQLAsyncRequestAsynchronousActivity.java).

**2. One conversion point.** `GraphQLOps.config(graphqlClient)` copies the
resource into the plain `GraphQLConfig` settings object and throws
`NOT_CONFIGURED` ("No GraphQL Client shared resource is selected…") when
nothing is picked. `judge(...)` splits a response into data/errors/extensions
and, when *Fail On GraphQL Errors* is on (the default), throws a
`GRAPHQL_ERRORS` fault; switch it off to receive partial `data` together
with `errorsJson`.

**3. Transport behaviour worth knowing** (in `GraphQLTransport`, settings in
`GraphQLConfig`):

- One JDK `HttpClient` (connection pool) per connection settings, shared via
  the resource's `getSharedState()` — all activities using one resource
  instance share the pool and the OAuth token. Only JDK types go in shared
  state, because each activity runs in its own bundle/class loader.
- Retries: queries retry connection failures and HTTP 429/502/503/504 with
  exponential backoff, jitter and `Retry-After` (capped). A mutation is
  retried **only** when the connection was never established — once the
  request was sent it may already have created the order. A 500 is not
  retried.
- OAuth2 client credentials: the token is cached in shared state and renewed
  30 seconds before expiry; one HTTP 401 triggers a single token refresh and
  retry.
- Error codes you can branch on: `INVALID_REQUEST`, `NOT_CONFIGURED`,
  `CONNECTION_FAILED`, `TIMEOUT`, `AUTH_FAILED`, `HTTP_ERROR`,
  `INVALID_RESPONSE`, `GRAPHQL_ERRORS`, `CANCELLED`.

**4. TLS and identity from BW resources.** `GraphQLTls.contextOf(resource)`
takes the picked SSL Client (`getSslClientReference().getResource()`) and
reads its SSL context via `getIdentityTrust().getSSLContext()` (through
reflection, so no trinity-package import is needed); when none is picked it
returns `null` and the plain trust/key-store fields are used.
`GraphQLIdentity` does the same for user/password from a picked Identity
Provider. In Studio you create those BW resources in the project first
(a `.sslClientResource` / `.sipResource` file), then pick them in the
GraphQL Client editor — the two files under `fixtures/` are ready-made
examples of exactly that.

**5. Subscriptions.** `GraphQLSubscriptionEventSource` is a starter: with
*Use WebSocket For Subscriptions* on the resource it speaks
`graphql-transport-ws` (`connection_init`/`connection_ack`, ping/pong) and
reconnects after *Reconnect Delay*; otherwise it polls the query over HTTP
at the activity's polling interval and, by default (*Emit Only Changes*),
raises an event only when the data changed. Each event's `dataJson` is the
subscription payload that starts the process.

Logging goes through the activity logger at `debug` level; enable *Log
Payload* (Advanced tab) to see request/response bodies. Advanced-tab
properties can be `null` until edited in Studio — the logic treats `null` as
the descriptor default, and you should follow that pattern in your own code.

## Step 5 - Build

```bash
python -m palettekit.cli build -d examples/graphql-connector/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (43 jar/feature lines omitted):

```console
[palettekit] javac com.tibco.bw.palette.graphql.palette.graphql.runtime.graphqlquery (26 files)
[palettekit] javac com.tibco.bw.palette.graphql.palette.graphql.runtime.graphqlasync... (27 files)
[palettekit] publishing p2 repository
  Generation completed with success [11 seconds].
[palettekit] demo archive <workdir>/build/dist/GraphQL-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`build` runs EMF code generation, compiles the design, model and runtime
bundles (your `logic/` files are compiled here — a compile error in `logic/`
stops the build with the file and line), publishes the p2 repository and
assembles `build/dist/palette/1.0.0/` plus `GraphQL-1.0.0.zip`.
`--no-install` keeps your BW installation untouched.

## Step 6 - Install

> The install step was **not run by the author of this guide** (Studio was in
> use on the verification machine). It is documented from
> [running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/).

```bash
python -m palettekit.cli install -d examples/graphql-connector/palette.yaml -o build --bw-home "$BW_HOME"
```

**Close Business Studio first**, run the command, then restart Studio.
Install copies the palette into `$BW_HOME`, writes the `.link` file BW reads
at startup and p2-installs the design bundles. Verify by expanding the
**GraphQL Connector** drawer in the palette view (four activities) and by
checking that **GraphQL Client** appears among the shared-resource types you
can create in a BW project.

## Step 7 - Use it in BusinessWorks Studio

> The Studio clicks below were **not verified by the author of this guide**.
> Wording follows the documented standard flow in
> [running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/)
> and the [tutorial](https://mpandav-tibco.github.io/bw6-plugin-sdk/tutorial/).

1. Create (or open) a BW module and application. If you want the BASIC +
   Identity Provider path, first create the BW resources it references — an
   SSL Client for HTTPS with a custom trust store, and/or an Identity
   Provider — in the project. The files in `fixtures/` show what those
   resource files look like.
2. Create a **GraphQL Client** shared resource. Fill Host/Port/GraphQL Path
   for your server. Pick an Authentication Type and watch the editor show
   only that mode's fields. For a local test server: tick off *Enable
   SSL/TLS* (plain HTTP) or leave it on with your server's certificate in
   the JVM trust store; a picked SSL Client overrides the plain store fields.
3. Open a process: drag **GraphQLSubscription** onto the canvas first (it is
   the starter, so it starts the process), set its Subscription Query in the
   General tab, then drag **GraphQLQuery** after it.
4. On each activity pick your GraphQL Client instance in the *GraphQL
   Client* property. Optionally list operation names in the client's
   **Operations** field — the Operation Name combo then offers them.
5. Map the query input, e.g. `query = "query { viewer { name } }"`,
   `variablesJson = "{}"`.
6. Run: right-click the `.application` project, **Run As > BW Application**
   (or **Debug As**). Read `statusCode`/`dataJson`/`responseJson` from the
   query output; a subscription delivers one process instance per event.
   Turn on *Log Payload* (Advanced tab) plus a debug logger if a call fails
   and you need to see the request/response.

Known gotcha: after installing a new palette version, a run can fail with
`Missing Constraint: Require-Capability com.tibco.bw.palette`. Delete the
old BWApplication run configuration (**Run > Run Configurations**) and run
again so Studio regenerates it.

## Step 8 - Generate and run a demo application (optional)

Two different "run it without Studio clicking" paths exist; neither was run
by the author of this guide (both need BW/Studio state or an install):

- **Generated demo application** —
  `palettekit test --generate-demo` creates a module, `.application` project
  and main process with BW's headless designer (`bwdesign`), writes sample
  property values and simple mappings, and validates (optionally exports an
  EAR with `--demo-export`). The palette must already be installed. Output
  lands in `build/demo-bwapp/` by default. See
  [the bwdesign section](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).
  For reference:

  ```bash
  python -m palettekit.cli test -d examples/graphql-connector/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
  ```

- **Engine-free self test of the logic** — `tests/GraphQLConnectorSelfTest.java`
  exercises the JSON parser, settings, request building and HTTP transport
  (headers, every auth mode, retries, timeouts, OAuth caching) against a
  throw-away local HTTP server. No BW engine and no JUnit needed:

  ```bash
  GEN=build
  SR="$(ls -d $GEN/workspace/*graphqlclient.runtime)"
  SRRT="$(ls $BW_HOME/bw/*/system/shared/com.tibco.bw.sharedresource.runtime_*.jar | head -1)"
  mkdir -p /tmp/gql-test
  javac -d /tmp/gql-test -cp "$SR:$SRRT" examples/graphql-connector/logic/GraphQL{Json,Config,Result,Request,Exception,Transport,Ops,Tls}.java \
    examples/graphql-connector/tests/GraphQLConnectorSelfTest.java
  java -cp "/tmp/gql-test:$SR:$SRRT" com.tibco.bw.palette.graphql.palette.graphql.runtime.GraphQLConnectorSelfTest
  ```

  On Windows use `;` instead of `:` in the classpath. Expect a final line
  `GraphQLConnectorSelfTest: N checks passed`.

## Try it yourself

1. **Add an auth mode field.** Add an optional `tenantId` string field to
   the Authentication section and a `visibleWhen` on `authType` equals
   `BEARER_TOKEN`. Re-run `validate`/`plan`/`build`: the resource interface
   gains `getTenantId()`, and the editor shows the field only for bearer
   tokens.
2. **Turn off fail-on-errors.** In Studio set *Fail On GraphQL Errors* off
   on a query that returns partial data plus `errors`, run again, and check
   that `dataJson` and `errorsJson` arrive together instead of a fault.
3. **Retry behaviour.** Set `maxRetries` to 2 on the client and point Host
   at a closed port: the query faults with `CONNECTION_FAILED` after
   retries, while a mutation against an unreachable host faults without
   resending data that never left.
4. **Operations combo.** Put `GetViewer,CreateOrder` in the client's
   Operations field, rebuild (no descriptor change needed — it is a value),
   reinstall, and pick a different client instance on the activity: the
   Operation Name combo refreshes to that instance's list.
5. **Subscription polling.** Leave WebSocket off, set *Emit Only Changes*
   off and a short polling interval: the starter now starts a process per
   poll even when the data is unchanged; turn it back on and duplicate
   events stop.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Fault `NOT_CONFIGURED`: "...has no host" | Host empty on the picked GraphQL Client | Set Host on the shared resource instance (not the activity) |
| Fault `NOT_CONFIGURED`: "OAuth Token URL is required..." | `authType` is `OAUTH2_CLIENT_CREDENTIALS` but the token URL field is empty | Fill OAuth Token URL (it only shows for that auth type) |
| Fault `NOT_CONFIGURED`: selected SSL Client "...is not available" | The SSL Client resource named in the client is not in the deployed project | Create/pick a valid SSL Client in the project, or clear the field to use the plain store fields |
| Fault `GRAPHQL_ERRORS` on a response that also has data | *Fail On GraphQL Errors* is on (default) and the server returned an `errors` array | Keep it on for hard failures, or turn it off to inspect partial `data` + `errorsJson` |
| Mutation not retried after a failure | By design: once the request was sent, retrying could duplicate the mutation | Only connection-never-established failures retry for mutations; make the server operation idempotent if you need retries |
| HTTP 401 keeps failing with OAuth2 | Token endpoint/scope wrong, or clock skew | Check Token URL/Client ID/Secret/Scope; the client refreshes once per call on 401, then faults `AUTH_FAILED`/`HTTP_ERROR` |
| No request logs | *Log Payload* off, or no debug logger enabled | Enable Log Payload on the activity and a debug-level ActivityLogger |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration after (re)install | **Run > Run Configurations**: delete the old configuration, run again |
| Palette not visible in Studio | Studio open during install, or not restarted | Close Studio, install, restart Studio |

## Next steps

- [Multi Shared Resource Demo](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-sr-demo/)
  — a smaller two-resource palette to practise binding by name.
- [UI Showcase](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/)
  — every shared-resource field key (controls, groups, tables) in one place.
- [Writing activity logic](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/)
  for the typed sync/async/starter contract, faults and `processContext()`.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/)
  for `valuesFrom`, conditional rules and native resource references.
