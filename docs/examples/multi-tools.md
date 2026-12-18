# Multi Tools

Two activities in one palette drawer. `Alpha` prefixes text with a label;
`Beta` multiplies a number by a factor. The lesson is composition: one
descriptor, one install, two independent activities - one with a fixed schema,
one whose schema the Studio user picks per process instance.

![The Alpha activity editor in real Studio.](../assets/example-multi-tools.png)

*The Alpha activity editor in real Studio.*

## What it shows

- several activities under one `activities:` list
- `schema: inline` versus `schema: dynamic`
- what a dynamic selection means at run time: the chosen QName is stored in
  the activity model and your logic must honour it
- how the generator keeps one design bundle, one model bundle and one runtime
  bundle per palette (two features: design and model)

## Run it

From the repository root:

```bash
cd examples/multi-tools
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

In Studio, both activities appear under **Multi Tools**. For `Beta`, open the
Input/Output Editor and choose the root elements before running.

## Key descriptor

```yaml
activities:
  - name: Alpha
    kind: sync
    schema: inline
    property: { name: mode, label: Mode, default: "a" }
    input: [{ name: text, type: string }]
    output: [{ name: result, type: string }]

  - name: Beta
    kind: sync
    schema: dynamic
    property: { name: factor, label: Factor, default: "2" }
```

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/multi-tools) · [Dynamic schema logic](../ACTIVITY-LOGIC.md#dynamic-schema-activities) · Next: [Inheritance](inheritance.md)
