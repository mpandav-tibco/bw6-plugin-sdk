# Examples

Every example below is a real, runnable palette from the
[`examples/`](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples)
directory. Each page includes that example's `README.md` verbatim (from its
title onward), so the site and the repository always agree.

![Palette library overview](../assets/palette_library.png)

*What the example palettes look like once installed in Studio.*

Start with the small ones and grow: **Starter Only** shows a starter,
**Demo Tools** a complete single activity, **Multi Tools** and
**Multi-file Descriptor** show composition, and **SDK Palette** /
**GraphQL Connector** / **UI Showcase** exercise the whole vocabulary.

| Example | What it shows | Level |
|---|---|---|
| [Starter Only](starter-only.md) | The smallest palette: one starter (event source) activity | Beginner |
| [Demo Tools](demo-tools.md) | A complete single activity: nested schemas, a property, a fault and a bundled demo app | Beginner |
| [Multi Tools](multi-tools.md) | Two activities in one palette - one inline schema, one dynamic | Intermediate |
| [Multi-file Descriptor](multifile-descriptor.md) | Splitting a descriptor across files with `ref:` and shared-resource fragments | Intermediate |
| [Dynamic Schema](dynamic-schema.md) | An activity whose input/output is chosen in the Input/Output Editor | Intermediate |
| [Property Rules](property-rules.md) | Conditional visibility and validation of activity properties | Intermediate |
| [Schema Import](schema-import.md) | Reuse an XSD/WSDL contract for input, output and fault | Intermediate |
| [Inheritance](inheritance.md) | Share properties and faults between activities with abstract templates and extends | Intermediate |
| [Custom Tab](custom-tab.md) | A user-owned custom tab section on an activity | Intermediate |
| [Async Activity](async-activity.md) | An asynchronous activity that resumes through the BW async callback | Intermediate |
| [Signal-In Activity](signalin-activity.md) | An activity that receives signals from a running process | Intermediate |
| [SDK Palette](sdk-palette.md) | Every activity shape - starter, sync, async, inline and dynamic schemas - plus a shared resource | Advanced |
| [UI Showcase](ui-showcase.md) | Every shared-resource field key in one descriptor | Advanced |
| [GraphQL Connector](graphql-connector.md) | A full connector: one resource, four activities, logic in plain Java | Advanced |
| [Multi Shared Resource Demo](multi-sr-demo.md) | Two shared resources in one palette, bound to a sender and a starter | Advanced |
| [API Connection Shared Resource](sharedresource-apiconnection.md) | A hand-written BW6 shared-resource palette driven by `build.py` | Advanced |
| [SR Template Packs](sr-packs.md) | Reusable shared-resource fragments that other palettes pull in with `ref:` | Intermediate |

!!! note "BW_HOME"
    Most examples build and install with
    `--bw-home "$BW_HOME"`. Generation and validation work without a BW
    installation; `build`, `install` and the engine need TIBCO BusinessWorks 6
    and Business Studio.
