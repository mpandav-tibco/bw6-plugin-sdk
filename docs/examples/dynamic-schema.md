# Dynamic Schema

An activity whose input and output shape is not fixed in the descriptor. The
designer picks the root elements in Studio's Input and Output Editor, and the
runtime code branches on the selected element.

**What it shows:** `schema: dynamic`, the QName stored in the activity model,
and the one thing your logic must do itself.

The full walkthrough is in the repository:
[examples/dynamic-schema](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/dynamic-schema).

[Back to examples](index.md)

![RouteMessage in real Studio.](../assets/example-dynamic-schema.png)

*RouteMessage in real Studio.*

![The Input Editor tab with the schema picker.](../assets/example-dynamic-schema-input-editor.png)

*The Input Editor tab with the schema picker.*
