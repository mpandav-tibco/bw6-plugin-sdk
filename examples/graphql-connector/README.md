# GraphQL Connector

> **This is an example, not part of the SDK.** PaletteKit contains no GraphQL
> code. Everything GraphQL-specific lives in this folder, and the SDK only
> turns `palette.yaml` into a BW palette. See
> [What the SDK does and what you write](#what-the-sdk-does-and-what-you-write).

**Motive:** a complete connector built on PaletteKit, with its logic in plain
Java under `logic/`. One `GraphQLClient` shared resource drives four activities:

| Activity | Kind | What it does |
| --- | --- | --- |
| `GraphQLQuery` | sync | Runs a query; idempotent, so transient failures are retried |
| `GraphQLMutation` | sync | Runs a mutation; never retried after the request was sent |
| `GraphQLAsyncRequest` | async | Same request, but the engine thread is released while waiting |
| `GraphQLSubscription` | starter | Starts a process per event, over `graphql-transport-ws` or by polling |

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## Build and install

```bash
./bin/palettekit validate -d examples/graphql-connector/palette.yaml
./bin/palettekit build    -d examples/graphql-connector/palette.yaml -o /tmp/graphql-connector \
  --bw-home "$BW_HOME" --no-install
./bin/palettekit install  -d examples/graphql-connector/palette.yaml -o /tmp/graphql-connector \
  --bw-home "$BW_HOME"
```

Restart Studio, create a **GraphQL Client** shared resource and drop the
activities from the **GraphQL** drawer onto a process.

## The shared resource

| Section | Fields |
| --- | --- |
| Connection | host, port, base path, endpoint path, connect and request timeouts, follow redirects, WebSocket switch and path |
| SSL/TLS | *Enable SSL/TLS*, a BW **SSL Client** shared resource (its trust store, identity and protocol settings are used), or plain trust and key store fields when no SSL Client is chosen; validate server certificate |
| Authentication | `NONE`, `BASIC`, `BEARER_TOKEN`, `API_KEY`, `OAUTH2_CLIENT_CREDENTIALS`, each showing only its own fields; BASIC can take its user name and password from a BW **Identity Provider** shared resource instead of the plain fields |
| Advanced | default headers (name/value table), max retries, retry backoff, proxy |

The HTTP client, the OAuth token and its expiry are kept in the resource's
`getSharedState()`, so all activities that use one resource instance share one
connection pool and fetch one token.

## Behaviour worth knowing

- **Faults carry data.** Every failure is a fault with `errorCode`,
  `errorMessage` and `details`; read them in an error branch as
  `$_error_GraphQLQuery//errorCode`. Codes: `INVALID_REQUEST`,
  `NOT_CONFIGURED`, `CONNECTION_FAILED`, `TIMEOUT`, `AUTH_FAILED`,
  `HTTP_ERROR`, `INVALID_RESPONSE`, `GRAPHQL_ERRORS`, `CANCELLED`.
- **GraphQL errors.** With *Fail On GraphQL Errors* on (the default) an `errors`
  array faults. Switch it off to receive partial `data` together with
  `errorsJson`.
- **Retries.** Queries retry connection failures and HTTP 429/502/503/504 with
  exponential backoff, jitter and `Retry-After`. Mutations retry only when the
  connection was never established. A 500 is not retried.
- **OAuth 2.0.** The client-credentials token is cached and renewed 30 seconds
  before it expires; one `401` triggers a single refresh and retry.
- **Subscriptions.** With WebSocket on, the starter speaks `graphql-transport-ws`
  (subprotocol, `connection_init`/`connection_ack`, ping/pong) and reconnects
  after *Reconnect Delay*. Otherwise it polls over HTTP and, by default, emits
  only when the data changed.
- **Per-call headers** go in the `headersJson` input and win over the resource's
  default headers.

## Limits

- A shared resource can reference BW shared resources through the SSL Client and
  Identity Provider fields; OAuth configuration, HTTP proxy and thread pool
  references are not wired yet; see
  [support matrix](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/support-matrix.md). TLS, user/password and OAuth
  settings remain plain fields of this resource as the fallback.
- Advanced-tab properties are `null` until edited in Studio; the logic treats
  `null` as the default.
- Logging goes through `ActivityLogger.debug` (BW's `info`/`warn` need message
  bundles); enable *Log Payload* and a debug logger to see requests.

## Tests

The connector's logic is plain Java, so its pure parts need neither BW nor
JUnit. `tests/GraphQLConnectorSelfTest.java` covers the JSON parser, settings,
request building and the HTTP transport (headers, every auth mode, retries,
timeouts, OAuth caching, one client per resource) against a throw-away local
server:

```bash
GEN=/tmp/graphql-connector            # output of the build above
SR="$(ls -d $GEN/workspace/*graphqlclient.runtime)"
mkdir -p /tmp/gql-test
SRRT="$(ls $BW_HOME/bw/*/system/shared/com.tibco.bw.sharedresource.runtime_*.jar | head -1)"
javac -d /tmp/gql-test -cp "$SR:$SRRT" examples/graphql-connector/logic/GraphQL{Json,Config,Result,Request,Exception,Transport,Ops,Tls}.java \
  examples/graphql-connector/tests/GraphQLConnectorSelfTest.java
java -cp "/tmp/gql-test:$SR:$SRRT" com.tibco.bw.palette.graphql.palette.graphql.runtime.GraphQLConnectorSelfTest
```

(use `;` instead of `:` in the classpath on Windows). For an end-to-end test in
the headless engine, create the test application with `bwdesign`
(`$BW_HOME/bw/<version>/bin/bwdesign`): `system:createBWApplicationModule`,
`system:createActivity <module> <process> bw.graphql.graphqlquery` and
`system:linkActivity` build the processes, then run it with
`palettekit engine`. Application creation is deliberately not part of the SDK.

## What the SDK does and what you write

A connector is two things: a **descriptor** that says what the palette looks
like, and **logic** that says what it does. PaletteKit generates all the BW
plumbing between them.

| | You write (this folder) | PaletteKit generates (`build`) |
| --- | --- | --- |
| Palette | `palette.yaml`: name, icon, the `GraphQLClient` resource, four activities with their properties, inputs, outputs and faults | The Eclipse/OSGi bundles for the palette: model, design (Studio UI), runtime and feature; plugin and manifest files; the activity XSDs |
| Shared resource | The fields, sections, `visibleWhen` rules, the `sslClient` reference field | The resource's model, Studio editor, runtime factory and implementation, the bind/unbind code for the referenced SSL Client, and `getSharedState()` |
| Activity runtime | `logic/GraphQLQuerySynchronousActivity.java`, `GraphQLMutation...`, `GraphQLAsyncRequest...`, `GraphQLSubscription...`: what each activity does with its input | The typed base class for each sync activity (input reading, output writing, fault classes, resource injection) and the starter/async skeletons on first build |
| GraphQL itself | `GraphQLRequest`, `GraphQLTransport`, `GraphQLWebSocket`, `GraphQLJson`, `GraphQLXml`, `GraphQLResult`, `GraphQLConfig`, `GraphQLOps`, `GraphQLTls`, `GraphQLException`: HTTP/WebSocket calls, retries, auth modes, OAuth token cache, JSON parsing, TLS | Nothing |
| Build and install | Nothing | Compile, package, verify, the link file and the Studio install |
| Tests | `tests/GraphQLConnectorSelfTest.java` for the logic | The SDK's own unit tests cover the generated code |

How the pieces meet at run time:

1. You pick a **GraphQL Client** resource on an activity. BW injects the
   resource object into the generated `@Property` field of your activity.
2. Your logic calls `r.getHost()`, `r.getAuthType()` and so on. These getters
   are generated from the fields in `palette.yaml`.
3. For a field with `resourceType` (here `sslClient`), the SDK generates
   `r.getSslClientReference()`; your code reads BW's own SSL Client through it
   (see `GraphQLTls.java`).
4. A failure is thrown as the generated fault type with `errorCode`,
   `errorMessage` and `details`.

Rule of thumb: if it would be the same for a REST, Kafka or any other connector,
it is the SDK's job. If it mentions GraphQL, HTTP semantics or your product, it
is yours, and it goes in `logic/`.

The folder `logic/` is yours after the first build: PaletteKit never overwrites
a file there.
