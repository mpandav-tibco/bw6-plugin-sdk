# Inheritance

Two activities and one shared resource that **inherit their common parts**
from abstract templates instead of repeating them. The templates are validated
but never generated; only the concrete children reach Studio.

![FetchOrder's inherited properties in real Studio.](../assets/example-inheritance.png)

*FetchOrder's inherited properties in real Studio.*

![The API Connection shared-resource editor with inherited and overridden fields.](../assets/example-inheritance-sr-editor.png)

*The API Connection shared-resource editor: Port `8443` overrides the inherited
`8080`; Host and Timeout (ms) come from the abstract base.*

## What it shows

- `abstract: true` templates and `extends: <Name>` with merge-by-name rules
- inheritance for shared resources as well as activities
- overrides that keep their position, and merged input/output/fault schemas
- load-time errors for unknown parents, cycles and conflicting kinds

## Try it

Build and install it with the [shared run commands](index.md#run-any-example).
Studio shows exactly two activities, `FetchOrder` and `SubmitOrder`, and one
shared resource, `API Connection`. There is no `BaseCall` activity or
`BaseConnection` resource to create; the templates exist only in
`palette.yaml`.

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/inheritance) · [Descriptor inheritance](../DESCRIPTOR.md#inheritance) · Next: [GraphQL Connector](graphql-connector.md)
