# Multi Tools

**Motive:** more than one activity in a single palette. `Alpha` uses an inline
schema; `Beta` uses a dynamic schema, so the same descriptor proves that the
generator gives every activity its own bundle set and identity.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/multi-tools/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/multi-tools/palette.yaml -o /tmp/multi-tools
./bin/palettekit build    -d examples/multi-tools/palette.yaml -o /tmp/multi-tools \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/multi-tools/palette.yaml -o /tmp/multi-tools \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio. No demo application is bundled, so create a new BW application
and process, open the **Palette** view and expand **Multi Tools**.

## 5. What to see and try

Both **Alpha** and **Beta** are in the drawer. Drop `Alpha`, open its Input and
Output tabs and see the fixed `text`/`result` schema. Drop `Beta`, use its
Input/Output Editor tabs to choose a schema, and notice that the activity
signature follows the selection while `Alpha` stays untouched.

## 6. Look for in the generated workspace

- two complete bundle sets, `...design.alpha` / `...design.beta` (plus
  `.feature.alpha` / `.feature.beta`)
- `...runtime.alpha/AlphaSynchronousActivity.java` and
  `...runtime.beta/BetaSynchronousActivity.java`
- `...design.beta/BetaInputEditorSection.java`,
  `BetaOutputEditorSection.java` and `BetaSchemaEditorTree.java` (dynamic only)
