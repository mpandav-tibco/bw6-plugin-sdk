# GraphQL Connector

**Motive:** a realistic shared-resource-heavy palette. One `GraphQLClient`
resource drives four activities (sync query/mutation, async request, starter
subscription) and shows the SR UI vocabulary in the wild: sections, hidden
transport fields, enums, `visibleWhen` rules, `valueMap`, native BW resource
viewers (resource and identity), the keyvalue control and activity properties
in General and Advanced tabs.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/graphql-connector/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/graphql-connector/palette.yaml -o /tmp/graphql-connector
./bin/palettekit build    -d examples/graphql-connector/palette.yaml -o /tmp/graphql-connector \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/graphql-connector/palette.yaml -o /tmp/graphql-connector \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application, then create a **GraphQL Client**
shared resource (Shared Resources -> New). Expand the **GraphQL Connector**
drawer for the four activities.

## 5. What to see and try

In the shared resource, switch Authentication Type between `NONE`, `BASIC`,
`BEARER_TOKEN`, `API_KEY` and `OAUTH2_CLIENT_CREDENTIALS` and watch the matching
fields appear. Change Scheme and see the port field follow via the value map.
Enable SSL/TLS to reveal the SSL Client resource viewer, and try the Identity
Provider viewer under BASIC. The Default Headers field is a name/value table.
Host, port and several timeouts are intentionally hidden - they still exist in
the model. Drop `GraphQLQuery` and `GraphQLAsyncRequest` in a process and
compare their property tabs.

## 6. Look for in the generated workspace

- `...graphqlclient.design/.../GraphQLClientConnectionSection.java`,
  `GraphQLClientAuthenticationSection.java`, `GraphQLClientSSLTLSSection.java`
- `...graphqlquery/GraphQLQuerySynchronousActivity.java` and
  `...graphqlasyncrequest/GraphQLAsyncRequestAsynchronousActivity.java`
- `...graphqlsubscription/GraphQLSubscriptionEventSource.java`
- the generated `graphqlclient.sharedresource.ecore` model: hidden host/port
  attributes are still there even though the UI does not render them
