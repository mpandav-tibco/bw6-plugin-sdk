# Demo Tools

A complete single activity, **PriceOrder**, that prices an order with nested
line items, discounts, tax and shipping. It follows Starter Only in the
learning path and covers the whole loop from descriptor to Studio.

![The PriceOrder activity editor in real Studio.](../assets/example-demo-tools.png)

*The PriceOrder activity editor in real Studio.*

## What it shows

- a synchronous activity with an inline schema
- nested (`object`), repeating (`array`) and enumerated (`enum`) fields
- a General-tab property (`taxRate`) and a typed fault with data
- a bundled demo application (`demo.appDir`) and the
  validate -> generate -> build -> install pipeline

## Try it

Build and install it with the [shared run commands](index.md#run-any-example).
The example ships a demo application in `bwapp/`. After install, open it in
Studio and run it, or run the generated `.bwt` suite with `palettekit test`.
The pricing logic is in `logic/PriceOrderSynchronousActivity.java`.

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/demo-tools) · [Writing activity logic](../ACTIVITY-LOGIC.md) · Next: [Multi Tools](multi-tools.md)
