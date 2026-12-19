# Local designer UI

`palettekit ui` opens a browser-based designer for `palette.yaml`. It is a
convenience layer: **the YAML file stays the source of truth** and every save is
validated with the same parser as `palettekit build`.

```bash
palettekit ui -d palette.yaml            # opens http://127.0.0.1:8765/
palettekit ui -d palette.yaml --port 9000 --no-browser
```

`--host` changes the bind address (default `127.0.0.1`).

Real startup transcript for the showcase descriptor (Ctrl-C stops the server):

```console
$ ./bin/palettekit ui -d examples/ui-showcase/palette.yaml --port 8899 --no-browser
[palettekit] designer: http://127.0.0.1:8899/  (editing <repo>/examples/ui-showcase/palette.yaml)
^C
[palettekit] designer stopped
```

If the descriptor does not exist yet, the designer starts from a small valid
starter descriptor and lets you save it.

## Layout

| Pane | Purpose |
|---|---|
| Tree (left) | Palette, shared resources grouped by section, activities and starters with properties/input/output/fault. Icons per node type, collapsible groups, compact type badges; `+` adds nodes. |
| Form (middle) | Editor for the selected node. Shared-resource fields expose the full descriptor vocabulary: type, control, section, enum, hidden, placeholder, readOnly, priority, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation, collapsible group, resource reference, value map and table columns. |
| YAML (right) | The exact document that will be saved, edited with CodeMirror (YAML highlighting, line numbers). Press **Apply YAML** to re-parse; **Save** (or Ctrl/Cmd-S) validates and writes the file. |
| Preview UI | Approximate rendering of the Studio sections and fields the descriptor produces: evaluated visibility/enablement against current values, module-property markers, group boxes, resource links, and clickable activity tabs (General / Advanced / Input / Output). |
| Workspace | The **Files** explorer lists the palette project directory (where `palette.yaml` and the rest of the plugin work live), previews any text file and opens it in the editor; new files can be created from here. |
| Pipeline | Runs Validate / Plan / Generate / Build / Install / Test against the saved descriptor. Generate/Build/Install/Test run as a background CLI job with streamed log output; BW home and output dir are configurable (BW home remembered). |
| Templates | Sample descriptors from the SDK examples (plus the built-in starter), previewed and loadable into the editor. |
| Reference | The descriptor reference (`docs/DESCRIPTOR.md`) with the supported keys and constraints, available offline in the UI. |

## Round-trip rules

- Editing YAML text directly preserves the file byte-for-byte until you save
  (comments included). Apply/Save are authoritative: they reset the round-trip
  state from the exact text in the pane.
- Editing the form merges the model onto the last round-trip document, so
  comments, anchors and quoting on untouched nodes survive. Install the
  optional `roundtrip` extra (`pip install -e ".[roundtrip]"` from a checkout;
  see the [install block](index.md#install)) to enable this; without
  `ruamel.yaml` the designer falls back to PyYAML and comments are dropped.
- Invalid descriptors are never written: save returns the parser error.

## Screenshots

Captured from `palettekit ui -d examples/ui-showcase/palette.yaml` at 1440x900.

**Palette tree with a shared-resource field selected.** Shared-resource fields
are grouped by their `section`, each with a type badge (`pwd` for the selected
Token field); activities and starters sit below.

![Palette tree with the Token field selected](assets/designer-tree-shared-resource.png)

**Field form.** Selecting Port in the tree shows its editor: type, label,
section, priority, the min/max validation and the `valueMap` that derives the
port from the scheme.

![Field form for the Port field](assets/designer-field-form.png)

**Preview modal.** The approximate Studio rendering: shared-resource sections
with rule-evaluated fields (hidden fields are dimmed and counted), and the
activity tabs (General / Advanced / Input Editor / Output Editor).

![Preview modal showing the approximate Studio UI](assets/designer-preview-modal.png)

**Files tab.** The palette project directory; clicking a file previews it in
the editor pane (the descriptor keeps the form on the left, other files switch
the pane to plain text).

![Files tab listing the palette project](assets/designer-files-tab.png)

**Pipeline bar.** Validate / Plan / Generate / Build / Install / Test run
against the saved descriptor; here a Validate run finished and its result is in
the log. Generate/Build/Install/Test stream a background CLI job into the same
log.

![Pipeline bar after a Validate run](assets/designer-pipeline-bar.png)

### In Studio

The screenshots above are the browser designer, and its **Preview** is
approximate. These are the real Studio screens for similar descriptors - compare
the structure with the actual SWT rendering.

![GraphQL Client shared-resource editor in Studio](assets/studio-sr-editor.png)

*The real Studio shared-resource editor for a GraphQL Client, with native SWT
controls. This is the graphql-connector example; the section/field structure
comes from the same descriptor vocabulary the preview sketches.*

![GraphQLQuery Input Editor in Studio](assets/studio-activity-input.png)

*The real Studio Input Editor for GraphQLQuery - the preview shows a subset of
the editor's tabs (General / Advanced / Input / Output).*

![Operation Name combo refreshed from the selected GraphQL Client](assets/ui-valuesfrom.png)

*`valuesFrom` in real Studio: after picking the GraphQL Client, the Operation
Name combo repopulates with the client's `Operations` values (`opAlpha`,
`opBeta`) and selects the current one.*

## HTTP API

The server also exposes a small HTTP API for scripting - state and config
(`/api/state`, `/api/config`), the schema (`/api/schema`), parse, validate,
save, plan, render, templates, reference, the pipeline job endpoints (`/api/run`,
`/api/job`) and the project file endpoints; the authoritative route list is in
`palettekit/ui/http_server.py`.

## Notes

- The preview is structural, not pixel-accurate: it shows sections, field
  order, controls, groups and conditional rules. Real SWT rendering is verified
  by building and installing the palette into Studio.
- The UI is read/write on the descriptor and shells out to the CLI for pipeline actions; it does not embed the build. Use `palettekit build` / `palettekit dev` alongside it.