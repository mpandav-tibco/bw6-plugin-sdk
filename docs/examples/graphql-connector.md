# GraphQL Connector

A realistic connector palette: one shared resource, **GraphQL Client**, and
four activities that use it - a query, a mutation, an asynchronous request and
a subscription starter. The GraphQL code is plain Java in `logic/`; PaletteKit
generates the Studio palette around it.

![GraphQLQuery in real Studio.](../assets/example-graphql-connector.png)

*GraphQLQuery in real Studio.*

## What it shows

- one large shared resource (33 fields, four editor sections) driving several
  activities
- conditional fields per authentication mode (`visibleWhen`, enum combos,
  password fields)
- references to built-in BW resources (SSL Client, Identity Provider)
- `valuesFrom` filling an activity combo from a shared-resource field
- typed faults, plus sync, async and starter activities in one palette

## Run it

From the repository root:

```bash
cd examples/graphql-connector
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

After install, create a **GraphQL Client** shared resource in a BW project and
configure host, TLS and authentication. A running GraphQL server is needed for
a meaningful Studio run; the build itself does not need one.

## Key descriptor

```yaml
sharedResources:
  - name: GraphQLClient
    displayName: GraphQL Client
    fields:
      - { name: host, type: string, label: Host, default: "localhost", section: "Connection" }
      - { name: port, type: int, label: Port, default: "443", section: "Connection" }
      - { name: endpointPath, type: string, label: GraphQL Path, default: "/graphql", section: "Connection" }
      - { name: useTls, type: boolean, label: Enable SSL/TLS, default: "true", section: "SSL/TLS" }
      - { name: authType, type: string, label: Authentication Type, default: "NONE",
          enum: [NONE, BASIC, BEARER_TOKEN, API_KEY, OAUTH2_CLIENT_CREDENTIALS], section: "Authentication" }

activities:
  - name: GraphQLQuery
    kind: sync
    resource: GraphQLClient
```

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/graphql-connector) · [Shared resources](../DESCRIPTOR.md#sharedresources) · Next: [UI Showcase](ui-showcase.md)
