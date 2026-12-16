# UI Showcase

**Motive:** exercise every shared-resource field key in one descriptor, so the
generated Studio UI can be inspected field by field.

| Area | Keys demonstrated |
|---|---|
| Layout | `section`, `priority`, `group` (collapsible), `hidden` |
| Controls | `control: spinner`, `control: keyvalue`, `control: file`, `enum`, `password`, `boolean`, `moduleProperty: false` |
| Rules | `visibleWhen` (`notEquals`), `enabledWhen`, `requiredWhen`, combined on one field |
| Validation | `validation: { regex, message }` and `{ min, max }` |
| Native BW | `resourceType`, `resourceFileExtension`, `resourceViewer: resource` and `identity` |
| Behaviour | `valueMap`, `readOnly`, `placeholder` |
| Arrays | `columns` with label, width and checkbox editor |
| Custom sections | `customSections` with hand-written `logic/design/ShowcaseClientDiagnosticsSection.java`; its two fields (`section: Diagnostics`) are model-only |
| Test connection | `testConnection: true` with hand-written `logic/design/ShowcaseClientConnectionTester.java` (validates Endpoint/Port, no network call) behind the generated button section |
| Icons | `palette.icon` and activity `icon` (`icons/palette.png`, `icons/activity.png`, both 32x32) |

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/ui-showcase/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/ui-showcase/palette.yaml -o /tmp/ui-showcase
./bin/palettekit build    -d examples/ui-showcase/palette.yaml -o /tmp/ui-showcase \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/ui-showcase/palette.yaml -o /tmp/ui-showcase \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application and then a **UI Showcase Client**
shared resource. Expand the **UI Showcase** drawer for the `RunShowcase`
activity. The drawer, the palette icon and the activity on the canvas show
the custom 32x32 PNGs from `icons/` instead of the generated placeholder
initials.

## 5. What to see and try

- `Scheme` changes `Port` (value map) and `Endpoint` rejects values that do not
  start with `http` (validation tooltip); `Port` is bounded 1-65535.
- `Region` is read-only; `Retries` is a spinner; `Certificate File` opens a file
  chooser; `Default Headers` is a name/value table.
- `Mode` controls the rest: `Token` appears (and gains a ` *`) in `TOKEN` mode,
  `Manual Hint` appears when mode is not `NONE`, and `Notes` is only editable in
  `TOKEN` mode. A field may declare several rules; they all apply at once.
- `Tenant` has no module-property marker; `Legacy Host` is hidden entirely.
- Sections are ordered by `priority` (Scheme first), and the **Audit Trail**
  group in Advanced starts collapsed.
- Under TLS, toggle `Use TLS` to show/hide the SSL Client resource viewer; the
  Identity Provider uses the identity viewer.
- `Tags` is an array with a two-column table (text and checkbox editors).
- The **Diagnostics** section is hand-written
  (`logic/design/ShowcaseClientDiagnosticsSection.java`): its Debug Level
  and Trace File text controls bind the two model-only fields declared with
  `section: Diagnostics`.
- Under the fields, the **Test Connection** button runs
  `logic/design/ShowcaseClientConnectionTester.java` off the UI thread and
  shows its result in the label next to it (with the shipped endpoint/port
  it reports OK; clear Endpoint to see a failure message).

## 6. Look for in the generated workspace

`...showcaseclient.design/.../sections/ShowcaseClientConnectionSection.java`,
`ShowcaseClientTLSSection.java`, `ShowcaseClientAdvancedSection.java` and
`ShowcaseClientTagsSection.java`. The `.ecore` model still contains
`legacyHost` even though the UI hides it.
