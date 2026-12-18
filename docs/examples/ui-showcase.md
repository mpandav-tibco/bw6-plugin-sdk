# UI Showcase

A small palette that exists to show every property control PaletteKit can
generate: a shared-resource editor with text, password, combo, checkbox,
spinner, file picker, key/value and table controls, conditional rules,
validation, native BW resource pickers, a custom section and a test button -
plus an activity with file, directory, datetime, table, activity-reference and
button properties.

![The UI Showcase Client shared-resource editor in real Studio.](../assets/example-ui-showcase-sr-editor.png)

*The UI Showcase Client shared-resource editor in real Studio.*

![The RunShowcase activity editor after reopening a saved table edit.](../assets/example-ui-showcase-activity.png)

*The RunShowcase activity editor after reopening a saved table edit.*

## What it shows

- shared-resource fields: sections, ordering, groups, validation, read-only and
  hidden fields, placeholders and value maps
- conditional `visibleWhen` / `enabledWhen` / `requiredWhen` rules
- native BW resource viewers and a design-time **Test Connection** button
- custom shared-resource sections and the `button` control with a design-time
  click handler
- activity property controls, including typed table rows

## Run it

From the repository root:

```bash
cd examples/ui-showcase
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

After install, create a **UI Showcase Client** shared resource in a BW project
and try the fields. The design-time handler for the test button lives under
`logic/design/`; the activity logic is under `logic/`.

## Key descriptor

```yaml
sharedResources:
  - name: ShowcaseClient
    displayName: UI Showcase Client
    testConnection: true
    customSections:
      - { name: Diagnostics, label: Diagnostics }
    fields:
      - { name: scheme, type: string, label: Scheme, default: HTTPS,
          enum: [HTTP, HTTPS], section: Connection, priority: 100 }
      - { name: port, type: int, label: Port, default: "443",
          section: Connection, validation: { min: 1, max: 65535 } }
```

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/ui-showcase) · [Descriptor properties](../DESCRIPTOR.md#properties) · [Back to examples](index.md)
