# Dynamic Schema

**Motive:** an activity whose input/output schema is not fixed by the
descriptor. `RouteMessage` declares `schema: dynamic`, so the generated design
plugin ships Input/Output Editor tabs and the QName model features that store
the designer's per-instance selection. The signature follows whatever the user
picks.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/dynamic-schema/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/dynamic-schema/palette.yaml -o /tmp/dynamic-schema
./bin/palettekit build    -d examples/dynamic-schema/palette.yaml -o /tmp/dynamic-schema \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/dynamic-schema/palette.yaml -o /tmp/dynamic-schema \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application and expand the **Dynamic Tools**
drawer in a process.

## 5. What to see and try

Drop `RouteMessage`. General shows `Routing Key`, Advanced shows
`Fail On Unknown`. Open the **Input Editor** tab and select/define an element
tree; do the same in **Output Editor**. The activity's input and output change
accordingly - unlike an inline-schema activity, nothing is hard-coded in the
descriptor. Change the selection again and observe that the saved process keeps
the chosen QNames.

## 6. Look for in the generated workspace

- `...design/routemessage/RouteMessageInputEditorSection.java`
- `...design/routemessage/RouteMessageOutputEditorSection.java`
- `...design/routemessage/RouteMessageSchemaEditorTree.java` and
  `RouteMessageSchemaCreationStrategy.java`
- QName features in the model plugin (`...model/.../RouteMessage.java` and the
  `.ecore`)
- `logic/RouteMessageSynchronousActivity.java` (your code; the typed base class is generated)
