# Local designer UI

`palettekit ui` opens a browser-based designer for `palette.yaml`. It is a
convenience layer: **the YAML file stays the source of truth** and every save is
validated with the same parser as `palettekit build`.

```bash
palettekit ui -d palette.yaml            # opens http://127.0.0.1:8765/
palettekit ui -d palette.yaml --port 9000 --no-browser
```

`--host` changes the bind address (default `127.0.0.1`).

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
  optional dependency (`pip install palettekit[roundtrip]`) to enable this;
  without `ruamel.yaml` the designer falls back to PyYAML and comments are
  dropped.
- Invalid descriptors are never written: save returns the parser error.

## HTTP API

The server exposes the same operations a future MCP server or editor plugin
could reuse:

| Endpoint | Body | Result |
|---|---|---|
| `GET /api/state` | - | `{path, yaml, model, ok, error}` |
| `GET /api/config` | - | `{ok, bwHome}` - detected BW home for pipeline runs |
| `GET /api/schema` | - | `{ok, schema}` - descriptor JSON Schema |
| `POST /api/parse` | `{yaml}` | `{ok, model}` or `{ok: false, error}` |
| `POST /api/render` | `{model}` | `{ok, error, yaml, preview}` |
| `POST /api/validate` | `{yaml}` | `{ok, error}` |
| `POST /api/save` | `{yaml}` | `{ok, path}` or 422 with the parser error |
| `GET /api/files` | - | `{ok, root, files: [{path, size}]}` for the palette project directory |
| `GET /api/file?path=` | - | `{ok, path, content}` for a text file in the project |
| `POST /api/file` | `{path, content}` | writes/creates a text file under the project root |
| `POST /api/plan` | `{model}` | `{ok, plan}` - the SDK plan text |
| `GET /api/templates` | - | `{ok, templates: [{name, path, yaml}]}` |
| `GET /api/reference` | - | `{ok, markdown}` - descriptor reference |
| `POST /api/run` | `{action, bwHome, out}` | starts `generate`/`build`/`install`/`test` as a background CLI job |
| `GET /api/job` | - | `{running, log, ok, action}` - poll job state and output |

## Notes

- The preview is structural, not pixel-accurate: it shows sections, field
  order, controls, groups and conditional rules. Real SWT rendering is verified
  by building and installing the palette into Studio.
- The UI is read/write on the descriptor and shells out to the CLI for pipeline actions; it does not embed the build. Use `palettekit build` / `palettekit dev` alongside it.

## Tests

- `python3 -m unittest discover -s tests` - SDK, generator and UI server tests.
- `npm test` - DOM smoke test of the designer frontend (jsdom): tree rendering,
  form edits calling `/api/render`, and saving the YAML pane.
