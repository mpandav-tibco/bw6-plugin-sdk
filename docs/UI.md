# Local designer UI

`palettekit ui` opens a browser-based designer for `palette.yaml`. It is a
convenience layer: **the YAML file stays the source of truth** and every save is
validated with the same parser as `palettekit build`.

```bash
palettekit ui -d palette.yaml            # opens http://127.0.0.1:8765/
palettekit ui -d palette.yaml --port 9000 --no-browser
```

If the descriptor does not exist yet, the designer starts from a small valid
starter descriptor and lets you save it.

## Layout

| Pane | Purpose |
|---|---|
| Tree (left) | Palette, shared resources grouped by section, activities with properties/input/output/fault. `+` adds nodes. |
| Form (middle) | Editor for the selected node. Shared-resource fields expose the full descriptor vocabulary: type, control, section, enum, hidden, placeholder, readOnly, priority, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation, collapsible group, resource reference, value map and table columns. |
| YAML (right) | The exact document that will be saved. Edit it directly and press **Apply YAML** to re-parse; **Save** validates and writes the file. |
| Preview UI | Approximate rendering of the Studio sections and fields the descriptor produces, including rule badges. |

## Round-trip rules

- Editing YAML text directly preserves the file byte-for-byte until you save
  (comments included).
- Editing the form re-serializes the model to YAML, so comments are dropped.
  Use the form for structure, the YAML pane for commented hand-editing.
- Invalid descriptors are never written: save returns the parser error.

## HTTP API

The server exposes the same operations a future MCP server or editor plugin
could reuse:

| Endpoint | Body | Result |
|---|---|---|
| `GET /api/state` | - | `{path, yaml, model, ok, error}` |
| `POST /api/parse` | `{yaml}` | `{ok, model}` or `{ok: false, error}` |
| `POST /api/render` | `{model}` | `{ok, error, yaml, preview}` |
| `POST /api/validate` | `{yaml}` | `{ok, error}` |
| `POST /api/save` | `{yaml}` | `{ok, path}` or 422 with the parser error |

## Notes

- The preview is structural, not pixel-accurate: it shows sections, field
  order, controls, groups and conditional rules. Real SWT rendering is verified
  by building and installing the palette into Studio.
- The UI is read/write on the descriptor only; it does not run builds. Use
  `palettekit build` / `palettekit dev` alongside it.
