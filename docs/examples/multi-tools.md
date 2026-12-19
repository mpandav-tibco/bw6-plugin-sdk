# Multi Tools

Two activities in one palette drawer. `Alpha` prefixes text with its Mode
property; `Beta` multiplies a number by a factor. The lesson is composition: one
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

## Try it

Build and install it with the [shared run commands](index.md#run-any-example).
In Studio, both activities appear under **Multi Tools**. For `Beta`, open the
Input/Output Editor and choose the root elements before running.

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/multi-tools) · [Dynamic schema logic](../ACTIVITY-LOGIC.md#dynamic-schema-activities) · Next: [Inheritance](inheritance.md)
