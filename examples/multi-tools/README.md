# Multi Tools - several activities in one palette

In this example you build a palette that contains **two** activities,
**Alpha** and **Beta**, in a single drawer called **Multi Tools**. Alpha
prefixes text with a label (`a: hello`). Beta multiplies a number by a
factor (`21` with the default factor becomes `42`). The lesson is
composition: one descriptor, one install, two independent activities -
one with a fixed schema, one whose schema the Studio user picks per
process instance.

Read [Demo Tools](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/demo-tools/)
first if palette, activity, property, input/output and fault are still new
to you; this guide assumes those ideas and teaches what changes when a
palette holds more than one activity.

## Use case

A small integration team maintains a handful of helper activities: one
tags text with a source label for a later routing step, another scales a
quantity by a configured factor. Shipping them as two separate palettes
means two installs, two versions and two drawers to keep in sync - for
twenty lines of Java each. Instead they ship one **Multi Tools** palette:
both activities install together, version together and appear side by
side. A process then uses Alpha and Beta like any other pair of steps:
map text into Alpha, read `result`; map a number into Beta, read
`doubled`.

## What you will learn

- Declaring several activities under one `activities:` list -
  [Descriptor reference, activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#activities)
- How the palette `name`/`package`/`displayName` apply to every activity
  in the palette - [Descriptor reference, palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#palette)
- The two schema modes: `inline` (fixed in the descriptor) versus
  `dynamic` (picked in Studio's Input/Output Editor) -
  [Descriptor reference, schema mode](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#schema-mode)
- What a dynamic selection means at run time: it is stored as a QName in
  the activity model and your logic must honour it -
  [Writing activity logic, dynamic schema activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/ACTIVITY-LOGIC/#dynamic-schema-activities)
- How the generator keeps one design, one model and one runtime bundle for
  the palette, and how `plan` reports it -
  [Concepts, palette](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/#palette)

## Before you start

You need:

- **TIBCO BusinessWorks 6.12 or 6.13** with Business Studio. This guide's
  commands were run against BW 6.13.
- **Python 3.10 or newer** (run here with Python 3.12). `build` uses the
  JDK bundled with BW; no separate JDK setup is needed.
- A checkout of this repository; run every command from its root.

Set `BW_HOME` to the folder that contains `bw/<version>` and `studio/`:

```powershell
# Windows, PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Windows, Git Bash
export BW_HOME="C:/tibco/bw6/6.13"

# macOS / Linux
export BW_HOME=/path/to/tibco_home/bw6/6.12
```

In PowerShell use `.\bin\palettekit.cmd ...`; in Git Bash and on
macOS/Linux use `./bin/palettekit ...` as below.

Allow about **20 minutes**, less if you already did Demo Tools.

## The files in this example

```text
examples/multi-tools/
  palette.yaml        the descriptor - you edit this (source of truth)
  logic/
    AlphaSynchronousActivity.java   Alpha's logic - you edit this
    BetaSynchronousActivity.java    Beta's logic - you edit this
  README.md           this guide
```

There is no bundled demo application and no shared resource here - the
point of the example is the activities themselves. Everything a build
writes goes under a `build/` directory you can delete and regenerate.

## Step 1 - Understand the descriptor

Open [`palette.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-tools/palette.yaml):

```yaml
palette:
  name: MultiTools
  displayName: Multi Tools
  package: com.acme.bw.multitools
  namespace: http://ns.acme.com/bw/palette/multitools
  version: 1.0.0
  provider: ACME Corp
```

Same shape as Demo Tools: `name` drives the activity type ids
(`bw.multitools.alpha`, `bw.multitools.beta`), `displayName` is the single
drawer label both activities share in Studio, `package` and `namespace`
apply palette-wide.

Then the two activities. Notice that the list is just two entries of the
kind you already know - nothing palette-level changes because there are
two:

```yaml
activities:
  - name: Alpha
    kind: sync
    schema: inline
    description: First activity, inline schema.
    property: { name: mode, label: Mode, default: "a" }
    input: [{ name: text, type: string }]
    output: [{ name: result, type: string }]

  - name: Beta
    kind: sync
    schema: dynamic
    description: Second activity, dynamic schema.
    property: { name: factor, label: Factor, default: "2" }
    input: [{ name: value, type: int }]
    output: [{ name: doubled, type: int }]
```

What differs is `schema`:

- **Alpha, `inline`**: the `input`/`output` lists are the schema, fixed
  for every use. Studio shows no Input/Output Editor tabs on Alpha; its
  Input tab always shows `text`, its Output tab always shows `result`.
- **Beta, `dynamic`**: the lists below it describe the *default* shape.
  In Studio, Beta gets Input and Output Editor tabs where the user picks
  the root element for this process instance. Generation produces the
  editor classes (`BetaInputEditorSection`, `BetaOutputEditorSection`,
  `BetaSchemaEditorTree`) and stores the pick in the activity model as a
  QName. Supporting a non-default element at run time is the logic's job
  (Step 4) - the descriptor default is what the shipped logic handles.

Each activity has one property in the General tab: Alpha's **Mode**
(default `"a"`, text) and Beta's **Factor** (default `"2"`, parsed as an
integer by the logic). Each activity's input/output fields are its own:
declared names may repeat across activities without colliding, because
every activity generates its own types (`AlphaInput`/`BetaInput`) in its
own Java package.

## Step 2 - Validate and plan

```bash
./bin/palettekit validate -d examples/multi-tools/palette.yaml
./bin/palettekit plan -d examples/multi-tools/palette.yaml
```

Real output:

```text
[palettekit] VALID: MultiTools 1.0.0 (2 activities, 0 shared resources)
Multi Tools 1.0.0
  package   com.acme.bw.multitools
  namespace http://ns.acme.com/bw/palette/multitools
  provider  ACME Corp

Activities (2):
  Alpha              sync     schema=inline   in=1  out=1  fault=0
  Beta               sync     schema=dynamic  in=1  out=1  fault=0

Shared resources (0):
  -

Generated bundles:
  one design, one model and one runtime plugin, plus one design and one model feature (5 Eclipse projects)

Per activity:
  Alpha: signature, palette entry, SCR component, SyncActivity
  Beta: signature, palette entry, SCR component, SyncActivity, input editor, output editor, QName model features
```

Read the per-activity lines: Alpha gets the four standard artifacts;
Beta additionally gets the input/output editors and the QName model
features. That is the whole difference between the schema modes, visible
before anything is generated. Two activities still mean five projects: one
design plugin registering both activities, one model plugin, one runtime
plugin, and a design and a model feature. Add one shared help bundle.

## Step 3 - Generate

```bash
./bin/palettekit generate -d examples/multi-tools/palette.yaml -o build
```

Real output:

```text
[palettekit] generated Studio help bundle com.acme.bw.multitools.palette.multitools.help
[palettekit] projects rendered at <workdir>/build/workspace
```

Under `build/workspace/` there is one bundle of each kind - `...design`,
`...model`, `...runtime` - plus the `...design.feature` and `...model.feature`
projects. Every activity keeps its own Java package inside the design bundle
(`...design.alpha`, `...design.beta`): Beta's package additionally contains
`BetaInputEditorSection.java`, `BetaOutputEditorSection.java` and
`BetaSchemaEditorTree.java`; Alpha's does not - `dynamic` really does switch
the generated artifacts.

Yours versus generated, as always: `palette.yaml` and the two files under
`logic/` are yours and are never overwritten (a missing one is created
once, with a `[palettekit] created ...` message). Everything under
`build/` is generated; each runtime package receives a *copy* of your
logic file with its package line rewritten to that activity's package,
which is why the file in `logic/` can keep one simple package
declaration.

## Step 4 - Write the activity logic

Both logic files are complete implementations - there are no TODO stubs
left to fill in. Walk through what each does.

[`AlphaSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-tools/logic/AlphaSynchronousActivity.java)
is the plain sync shape you know from Demo Tools:

```java
protected AlphaOutput execute(final AlphaInput input) throws Exception {
    final String text = input.getText();
    if (text == null || text.isEmpty()) {
        throw new IllegalArgumentException("text must not be empty");
    }
    final String mode = activityConfig == null || activityConfig.getMode() == null
            ? "a" : activityConfig.getMode();
    final AlphaOutput output = new AlphaOutput();
    output.setResult(mode + ": " + text);
    return output;
}
```

`input.getText()` is the `text` field; `activityConfig.getMode()` is the
**Mode** property. An empty text throws, which the generated base turns
into an activity fault (Alpha declares no fault schema, so the process
sees a plain fault carrying the message). With Mode `a` and text `hello`,
the output `result` is `a: hello`.

[`BetaSynchronousActivity.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/multi-tools/logic/BetaSynchronousActivity.java)
adds two ideas. First, the Factor property is text in the descriptor, so
the logic parses it (falling back to 2 when unset or not a number):

```java
protected BetaOutput execute(final BetaInput input) throws Exception {
    if (input.getValue() == null) {
        throw new IllegalArgumentException("value must not be null");
    }
    final int factor = parseFactor();
    final BetaOutput output = new BetaOutput();
    output.setDoubled(input.getValue() * factor);
    return output;
}
```

Second, the dynamic-schema contract. The typed `BetaInput`/`BetaOutput`
beans describe the descriptor default. If a user picks a different
element in Beta's Input/Output Editor, the pick is available as
`activityConfig.getInputElementQName()` / `getOutputElementQName()`
(`null` means the default). The shipped logic handles the default shape;
supporting a custom element means branching on those QNames in
`execute()` yourself - the generated base does not reshape output for
you. The file's header comment states this.

Neither activity needs `processContext()`: like PriceOrder, they neither
read job identity nor process resources. It remains available on both
generated bases if a later change needs it.

## Step 5 - Build

```bash
./bin/palettekit build -d examples/multi-tools/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed:

```text
[palettekit] rendering Multi Tools 1.0.0
[palettekit] generated Studio help bundle com.acme.bw.multitools.palette.multitools.help
[palettekit] workspace verification passed
[palettekit] EMF codegen com.acme.bw.multitools.palette.multitools.model (multitools.activity.alpha.genmodel, c5699ff71cf45a66)
[palettekit] EMF codegen com.acme.bw.multitools.palette.multitools.model (multitools.activity.beta.genmodel, c5699ff71cf45a66)
[palettekit] javac com.acme.bw.multitools.palette.multitools.model (22 files)
[palettekit] javac com.acme.bw.multitools.palette.multitools.design (13 files)
[palettekit] javac com.acme.bw.multitools.palette.multitools.runtime (26 files)
[palettekit] publishing p2 repository
  Generating metadata for ..
  Generation completed with success [2 seconds].
[palettekit] demo archive .../build/dist/MultiTools-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at .../build/dist/palette/1.0.0
```

Notice the build compiles **both** activities (separate EMF codegen,
separate `javac` per bundle) - an error in Beta's logic fails the build
even if you only touched Alpha. `--no-install` keeps your BW installation
untouched; the assembled palette is in `build/dist/palette/1.0.0/` and a
shareable `MultiTools-1.0.0.zip` beside it.

## Step 6 - Install

Close Business Studio first, then install, then restart Studio:

```bash
./bin/palettekit install -d examples/multi-tools/palette.yaml -o build --bw-home "$BW_HOME"
```

A successful install prints a reminder to restart Business Studio, plus
the run-configuration reminder: after installing a new palette, delete
any existing Studio BWApplication run configuration (Run > Run
Configurations) before the next run, or the run can fail with
`Missing Constraint: Require-Capability com.tibco.bw.palette` because the
old configuration still lists the previous bundles.

Verify: restart Studio, open the Palette view, expand **Multi Tools**.
Both **Alpha** and **Beta** should be listed in the one drawer.

Installing changes your BusinessWorks installation: close Business Studio
first and restart it afterwards. This step is documented in
[Running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/)
and the install command's own output.

## Step 7 - Use it in BusinessWorks Studio

There is no bundled demo application for this example, so you create a
small one.

!!! note "Studio steps not yet verified"
    These Studio steps follow the documented behaviour but have not yet
    been checked against a running Studio. If something looks different, see
    Troubleshooting below.

1. Restart Business Studio after Step 6.
2. Create a BW module and a `.application` project (the standard
   *New > BusinessWorks Application Module* / application creation flow in
   your Studio workspace), and a process in the module.
3. With a process starter in place (for example BW's Timer), drag
   **Alpha** from the **Multi Tools** drawer onto the canvas and link it
   after the starter.
4. Select Alpha. In the General tab, leave **Mode** at `a`. In the Input
   tab, map the literal text `hello` to `text` (Alpha's schema is fixed,
   so the tab simply shows that one field).
5. Drag **Beta** after Alpha and link it. Leave **Factor** at `2` in the
   General tab. Map the integer literal `21` to Beta's `value` input.
6. Right-click the `.application` project and choose **Run As > BW
   Application** (or **Debug As**). Alpha's `result` output should read
   `a: hello`; Beta's `doubled` output should be `42`.
7. Now open Beta and look at its tabs: unlike Alpha, Beta has Input and
   Output Editor tabs rather than fixed field lists. Anything you pick
   there is stored per instance as a QName; with the descriptor default
   selected (and the shipped logic), behaviour stays as in step 6.
8. Change Beta's **Factor** to `3` and run again: `doubled` becomes `63`,
   while Alpha is untouched - each activity reads only its own
   properties.

If a run right after install fails with `Missing Constraint:
Require-Capability com.tibco.bw.palette`, delete the old BWApplication
run configuration (Run > Run Configurations) and run again, as in Step 6.

## Step 8 - Generate and run a demo application (optional)

This palette declares no `demo.appDir`, which is exactly the case
`palettekit test --generate-demo` exists for. It drives BW's headless
designer (`bwdesign`) to create a module, a `.application` project and a
main process (a Timer starter feeding the palette's sync activity, with
sample property values and simple input mappings), then validates the
application. The palette must already be installed (Step 6) so BW can
resolve the activity types:

```bash
./bin/palettekit test -d examples/multi-tools/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

The generated projects go to `build/demo-bwapp/` (a failed run leaves an
existing demo untouched; `--force` replaces one). No `.bwt` test is
created. Import those projects into Studio and run as in Step 7. See
[Running and testing, Generate the demo application with bwdesign](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign)
for the details and options.

This step drives BW's headless designer and has not yet been checked
against a running BusinessWorks installation.

## Try it yourself

1. **Add a third activity.** Copy Alpha's entry in `palette.yaml`, rename
   it `Gamma`, give it an `output` field `shouted`, and create
   `logic/GammaSynchronousActivity.java` by copying Alpha's file and
   adjusting names (`GammaActivityBase`, `GammaInput`, `GammaOutput`,
   `activityConfig.getMode()` stays). Run `validate`, `plan` (it should
   now say 3 activities / 10 projects), rebuild, reinstall: Gamma appears
   in the same drawer.
2. **Flip a schema mode.** Change Alpha's `schema` to `dynamic`. Regenerate
   and confirm `plan` lists input/output editors for Alpha too, and that
   Alpha gains Input/Output Editor tabs in Studio after reinstall. The
   shipped Alpha logic still handles the descriptor default.
3. **Prove activity isolation.** Break Beta's logic on purpose (rename a
   setter), run `build --no-install`, and read the `javac` error: it names
   Beta's package only. Fix it, and note Alpha's classes recompiled
   untouched. Each activity keeps its own Java package inside the palette's
   one runtime bundle.
4. **Change a default.** Set Beta's Factor default to `"3"` in
   `palette.yaml`. New Beta instances in Studio start at 3; existing
   process instances keep their saved value. Rebuild and reinstall to see
   it - this is the descriptor-as-source-of-truth loop in miniature.
5. **Make Alpha fault with data.** Add a `fault:` list with an
   `errorCode` string field to Alpha, regenerate, then throw a typed
   `AlphaFaultException` from `execute()` when text is empty. In Studio,
   read `errorCode` from the fault variable in the error branch.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `[palettekit] INVALID: ...` on `validate` | Descriptor typo (for example `schema: inlinee`) or a duplicate activity name | Read the message, fix the descriptor; activity names must be unique because each gets its own Java package and palette entry in the palette's bundles |
| `pass --bw-home (or set BW_HOME) to the BW6 installation` on `build` | `BW_HOME` not set in this shell | Set it (see *Before you start*) or pass `--bw-home "$BW_HOME"` |
| Only one activity in the **Multi Tools** drawer | Install used `--no-studio`, or Studio was not restarted, or an older palette version is installed | Close Studio, run plain `palettekit install`, restart; check with `palettekit doctor --bw-home "$BW_HOME"` |
| Run fails with `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration from before the install | Delete it under *Run > Run Configurations*, run again |
| Beta's output does not change although you picked something in the Input/Output Editor | The editor selection is design-time only; the shipped logic handles the descriptor default element | Branch on `activityConfig.getInputElementQName()` / `getOutputElementQName()` in `execute()` to honour a custom element |
| Alpha faults with "text must not be empty" | The process mapped nothing (or an empty string) to `text` | Map a non-empty value in Alpha's Input tab |
| Beta multiplies by 2 no matter what Factor says | Factor property holds text that is empty or non-numeric in this instance, so the logic falls back to 2 | Set **Factor** to a plain integer such as `3` in Beta's General tab |
| `javac` error mentions a file under `build/workspace/.../runtime/.../beta/` although you edited `logic/` | Expected: the build compiles a package-rewritten copy of your logic file inside Beta's Java package in the palette's one runtime bundle | Fix the file under `logic/` named in the error, then rebuild |

## Next steps

- [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
  - the same palette idea, with the descriptor split across files and
  shared resources bound to activities.
- [Dynamic Schema](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/dynamic-schema/)
  - a closer look at `schema: dynamic` and the Input/Output Editors.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/)
  - every key, including kinds (`async`, `starter`) this example does not
  use.
- [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/) -
  starters, shared resources and build vs install in one page.
