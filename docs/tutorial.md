# Your first activity in 10 minutes

This is the shortest path from an empty directory to an activity you can see in
Business Studio. You will create a descriptor, shape one activity with input,
output and a fault, check it, open it in the designer, build it, install it and
set up an edit loop. It is a guided first activity: follow it end to end once,
then use the [User guide](USER_GUIDE.md) as the complete workflow reference.

The commands and outputs below are from a real checkout with BW6 installed.
`install` and `dev` change your BW/Studio installation, so run those when you
are ready to see the palette in Studio.

## Before you start

- Python 3.10+ and a JDK
- TIBCO BusinessWorks 6 and Business Studio for `build`, `install` and the
  engine (generation and validation work without them)
- The `palettekit` CLI - install it as described on the
  [home page](index.md#install); from a checkout you can also run
  `./bin/palettekit` without installing

Point it at your BW installation:

=== "macOS / Linux"

    ```bash
    export BW_HOME=/path/to/tibco_home/bw6/6.12    # your TIBCO installation
    ```

=== "Windows (PowerShell)"

    ```powershell
    $env:BW_HOME = "C:\tibco\bw6\6.12"             # your TIBCO installation
    ```

    Use `"$env:BW_HOME"` where the commands below say `"$BW_HOME"`.

`BW_HOME` is the TIBCO home that contains `bw/<version>` and `studio/`.
`palettekit doctor --bw-home "$BW_HOME"` checks it later.

## 1. Create the project

```bash
palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools
```

`init` writes three files:

```
my-tools/
  palette.yaml
  README.md
  logic/HelloSynchronousActivity.java
```

The logic file is yours: it is created once and never overwritten.

The starter descriptor already contains one valid sync activity:

```yaml
palette:
  name: MyTools
  displayName: MyTools
  package: com.acme.bw.mytools
  namespace: http://ns.example.com/bw/palette/mytools
  version: 1.0.0
  provider: Example Corp

activities:
  - name: Hello
    kind: sync
    schema: inline
    description: Returns a greeting.
    property:
      name: greeting
      label: Greeting
      default: Hello
    input:
      - { name: name, type: string }
    output:
      - { name: message, type: string }
```

Check it immediately:

```console
$ palettekit validate -d palette.yaml
[palettekit] VALID: MyTools 1.0.0 (1 activities, 0 shared resources)
```

That is the whole loop: edit `palette.yaml`, validate, repeat.

## 2. Shape the activity

Replace `palette.yaml` with this version - it renames the drawer to **My
Tools**, turns the activity into `Greet`, adds a fault schema and renames the
property:

```yaml
palette:
  name: MyTools
  displayName: My Tools
  package: com.acme.bw.mytools
  namespace: http://ns.example.com/bw/palette/mytools
  version: 1.0.0
  provider: Example Corp

activities:
  - name: Greet
    description: Builds a greeting for a name.
    kind: sync
    schema: inline
    property:
      name: salutation
      label: Salutation
      default: Hello
    input:
      - { name: name, type: string }
    output:
      - { name: message, type: string }
    fault:
      - { name: reason, type: string }
```

What each block does:

| Key | Effect |
|---|---|
| `palette` | identity of the plugin: drawer name, Java/Eclipse package, schema namespace, version |
| `activities[].name` | activity type name - also the `GreetInput`/`GreetOutput`/`GreetFault` element prefix |
| `kind` | `sync`, `async` or `starter` (event source) |
| `schema` | `inline` (fixed in the descriptor) or `dynamic` (Input/Output Editor) |
| `property` | a field in the activity's General tab |
| `input`, `output`, `fault` | the generated XSD schemas |

Validate again:

```console
$ palettekit validate -d palette.yaml
[palettekit] VALID: MyTools 1.0.0 (1 activities, 0 shared resources)
```

The [Descriptor reference](DESCRIPTOR.md) lists every key.

## 3. See what will be generated

```console
$ palettekit plan -d palette.yaml
My Tools 1.0.0
  package   com.acme.bw.mytools
  namespace http://ns.example.com/bw/palette/mytools
  provider  Example Corp

Activities (1):
  Greet              sync     schema=inline   in=1  out=1  fault=1

Shared resources (0):
  -

Generated bundles:
  design / model / runtime plugins + features (6 Eclipse projects)

Per activity:
  Greet: signature, palette entry, SCR component, SyncActivity
```

`plan` is the fastest way to check a change before rendering anything.

## 4. Open the designer and preview it

```bash
palettekit ui -d palette.yaml
```

This opens `http://127.0.0.1:8765/` in your browser (`--port` to change it,
`--no-browser` to just start the server). The designer is a view over the same
YAML:

- **Tree** (left) - the palette, its activities and each activity's
  properties/input/output/fault
- **Form** (middle) - an editor for every descriptor key
- **YAML** (right) - the exact document; **Save** validates before writing
- **Preview** - an approximate rendering of the Studio UI your descriptor
  produces: sections, field order, controls, conditional rules and the
  activity's General / Advanced / Input / Output tabs

Try it: select `Greet`, add another input field in the form, watch the YAML
pane update, open **Preview**, then **Save**. If the descriptor is invalid the
save is refused with the parser error - the designer never writes a broken
file.

The preview is structural, not pixel-accurate. Real SWT rendering is what you
verify in Studio in step 7. [Designer UI](UI.md) has screenshots of each pane.

## 5. Generate the Eclipse projects

```console
$ palettekit generate -d palette.yaml -o build
[palettekit] created .../my-tools/logic/GreetSynchronousActivity.java - this file is yours; it is never overwritten
[palettekit] projects rendered at build/workspace
```

```
build/workspace/
  com.acme.bw.mytools.palette.mytools.design           palette entry, sections, XSD
  com.acme.bw.mytools.palette.mytools.model            EMF activity model
  com.acme.bw.mytools.palette.mytools.runtime          activity implementation
  com.acme.bw.mytools.palette.mytools.{design,model,runtime}.feature
```

Two files are worth opening right away:

- `...design/schema/GreetSchema.xsd` - `GreetInput`, `GreetOutput` and
  `GreetFault`, generated from your field lists
- `logic/GreetSynchronousActivity.java` - your activity logic, created once
  and never overwritten

The schema, model, palette wiring, typed input/output classes and BW plumbing
are generated. The **business logic is yours**.

### Write the activity logic

`init` created `logic/HelloSynchronousActivity.java` for the starter `Hello`
activity. You renamed that activity to `Greet`, so PaletteKit created a fresh
`logic/GreetSynchronousActivity.java` and the `Hello` file is now unused.
Delete it, then open the `Greet` file:

```bash
rm logic/HelloSynchronousActivity.java        # PowerShell: Remove-Item logic\HelloSynchronousActivity.java
```

The new file is a stub that returns an empty output. Because `message` is a
required output field, **an unedited stub makes the activity fault at run
time** ("Required output field 'message' is not set"). Replace the body of
`execute()` with:

```java
    @Override
    protected GreetOutput execute(final GreetInput input) throws Exception {
        final String salutation = activityConfig == null || activityConfig.getSalutation() == null
                ? "Hello" : activityConfig.getSalutation();
        if (input.getName() == null || input.getName().isEmpty()) {
            throw new IllegalArgumentException("name must not be empty");
        }
        final GreetOutput output = new GreetOutput();
        output.setMessage(salutation + ", " + input.getName() + "!");
        return output;
    }
```

- `input.getName()` reads the typed input; there is no XML to handle.
- `activityConfig.getSalutation()` is the **Salutation** property from the
  General tab, named after the `property` you declared.
- `output.setMessage(...)` fills the typed output; required fields must be set.
- Any exception you throw becomes an activity fault.

Keep the generated `package` and `import` lines as they are. Save the file; the
next `build` compiles it, and later builds never overwrite it.
[Demo Tools](examples/demo-tools.md) is a larger activity with nested and
repeating fields, and [Writing activity logic](ACTIVITY-LOGIC.md) explains
the boundary in full.

## 6. Build the palette

```console
$ palettekit build -d palette.yaml -o build --bw-home "$BW_HOME" --no-install
[palettekit] rendering My Tools 1.0.0
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.mytools.palette.mytools.model (27f7a092d2d677d2)
[palettekit] javac com.acme.bw.mytools.palette.mytools.model (11 files)
[palettekit] javac com.acme.bw.mytools.palette.mytools.design (10 files)
[palettekit] javac com.acme.bw.mytools.palette.mytools.runtime (13 files)
[palettekit] jar com.acme.bw.mytools.palette.mytools.design_1.0.0.202612141552.jar
[palettekit] jar com.acme.bw.mytools.palette.mytools.model_1.0.0.202612141552.jar
[palettekit] jar com.acme.bw.mytools.palette.mytools.model_1.0.0.202612141552.jar
[palettekit] jar com.acme.bw.mytools.palette.mytools.runtime_1.0.0.202612141552.jar
[palettekit] feature com.acme.bw.mytools.palette.mytools.design.feature
[palettekit] feature com.acme.bw.mytools.palette.mytools.model.feature
[palettekit] feature com.acme.bw.mytools.palette.mytools.runtime.feature
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [0 seconds].
[palettekit] demo archive build/dist/MyTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at build/dist/palette/1.0.0
```

`--no-install` keeps this step from touching your BW installation. Any
`javac` `Note:` lines you see are compiler advisories about generated code,
not errors. Without `--no-install`, `build` also installs.

## 7. Install it and see it in Studio

```bash
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

This copies the palette to `$BW_HOME/bw/palettes/mytools/1.0.0`, writes the
`.link` file BW reads at startup, p2-installs the design bundles into Studio
and refreshes the launch configuration. Then:

1. Restart Business Studio.
2. Create (or open) a BW application and a process.
3. Expand the **My Tools** drawer in the palette view - `Greet` is there.
4. Drag `Greet` into the process, set **Salutation** in the General tab and
   map a string such as `"World"` to the **name** input (Input tab).
5. Run it: right-click the application project and choose **Run As > BW
   Application** (or **Debug As**). With the logic from step 5, the activity's
   `message` output should be `Hello, World!`; change **Salutation** and run again to
   see it change.

!!! warning "Do not import the generated palette projects"
    The palette is already installed in Studio and BW, so your workspace needs
    only your own application projects. Do **not** import
    `build/workspace/*` or the `demo/studio-projects/` folder from the zip into
    the workspace you run from. Their `design` project is a Studio-only plugin;
    in a *BW Application* launch it cannot resolve and Studio reports
    `Missing Constraint: Require-Bundle: com.tibco.bw.design`. See
    [Studio run reports unresolved bundles](faq.md#studio-run-reports-unresolved-bundles).

If the drawer does not appear, [FAQ: palette not visible](faq.md#palette-not-visible-in-studio-after-install)
has the checklist.

## 8. Iterate with `dev`

Once the palette is installed, stop rebuilding by hand:

```bash
palettekit dev -d palette.yaml -o build --bw-home "$BW_HOME"
```

`dev` watches the descriptor, the templates and `logic/`. On every change it
rebuilds and reinstalls the palette (Ctrl+C stops it; `--once` runs a single
cycle). Restart Studio after a cycle to pick up changed design bundles, then
rerun your process.

## What success looks like

After `install` and a Studio restart, the whole loop works when:

- [ ] **The palette appears in Studio's drawer** - expand **My Tools** in the
  Palette view and `Greet` is listed.

    ![Studio palette drawer showing the ACME Connect, Demo Tools, GraphQL Connector and Multi Tools palettes](assets/studio-palette-drawer.png)

    *Installed palettes in Studio's drawer.*

- [ ] **The shared-resource editor opens with the expected fields** - for a
  palette with a shared resource (for example
  [UI Showcase](examples/ui-showcase.md)), create the resource and check that
  the descriptor's sections, controls and defaults are shown.

    ![GraphQL Client shared-resource editor in Studio](assets/studio-sr-editor.png)

    *The shared-resource editor for a GraphQL Client resource.*

- [ ] **The activity validates** - `palettekit validate -d palette.yaml` prints
  `VALID`, and Studio accepts the activity's properties and mappings.

    ![MainProcess with a Timer feeding a GraphQLQuery activity](assets/studio-process.png)

    *Drag the activity into a process: Timer -> GraphQLQuery.*

- [ ] **`palettekit test` runs it in the engine** - the demo `.bwt` suite runs
  through the headless engine (needs BW and a Studio workspace).
- [ ] **`palettekit dev` picks up edits** - change `palette.yaml` (or a file in
  `logic/`) and the watcher rebuilds and reinstalls the palette.

## Next steps / getting help

- [Concepts](concepts.md) - palette, activity, starter, shared resource,
  schema, build vs install
- [User guide](USER_GUIDE.md) - the complete workflow reference, from install to
  Studio
- [Descriptor reference](DESCRIPTOR.md) - every supported key
- [Designer UI](UI.md) - what each pane does
- [Examples](examples/index.md) - from Starter Only to the full SDK Palette
- [Running and testing](running-and-testing.md) - `palettekit test`, the engine
  and JUnit 5
- [FAQ](faq.md) - common errors and fixes
- [CLI reference](CLI.md) - every command and option

Stuck? Run `palettekit doctor --bw-home "$BW_HOME"`, then open an issue at
[github.com/mpandav-tibco/bw6-plugin-sdk/issues](https://github.com/mpandav-tibco/bw6-plugin-sdk/issues)
with the command, the descriptor excerpt and the full error output.
