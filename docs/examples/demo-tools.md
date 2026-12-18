# Demo Tools

A complete single activity, **PriceOrder**, that prices an order with nested
line items, discounts, tax and shipping. It is the first example in the
learning path and covers the whole loop from descriptor to Studio.

![The PriceOrder activity editor in real Studio.](../assets/example-demo-tools.png)

*The PriceOrder activity editor in real Studio.*

## What it shows

- a synchronous activity with an inline schema
- nested (`object`), repeating (`array`) and enumerated (`enum`) fields
- a General-tab property (`taxRate`) and a typed fault with data
- a bundled demo application (`demo.appDir`) and the
  validate -> generate -> build -> install pipeline

## Run it

From the repository root:

```bash
cd examples/demo-tools
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

The example ships a demo application in `bwapp/`. After install, open it in
Studio and run it, or run the generated `.bwt` suite with `palettekit test`.
The pricing logic is in `logic/PriceOrderSynchronousActivity.java`.

## Key descriptor

```yaml
activities:
  - name: PriceOrder
    description: Prices an order with line items, discounts, tax and shipping.
    property:
      name: taxRate
      label: Tax Rate (%)
      default: "8.25"
    input:
      - { name: orderId, type: string }
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: quantity, type: int }
          - { name: unitPrice, type: decimal }
```

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/demo-tools) · [Writing activity logic](../ACTIVITY-LOGIC.md) · Next: [Multi Tools](multi-tools.md)
