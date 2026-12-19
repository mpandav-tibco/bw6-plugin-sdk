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

## Try it

Build and install it with the [shared run commands](index.md#run-any-example).
After install, create a **GraphQL Client** shared resource in a BW project and
configure host, TLS and authentication. A running GraphQL server is needed for
a meaningful Studio run; the build itself does not need one.

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/graphql-connector) · [Shared resources](../DESCRIPTOR.md#sharedresources) · Next: [UI Showcase](ui-showcase.md)
