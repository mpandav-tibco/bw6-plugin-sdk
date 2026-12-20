# Your first activity in 10 minutes

This is the shortest path from an empty directory to an activity you can see in
Business Studio. You will create a descriptor, shape one activity, write its
logic, build and install the palette, and run it. Follow it once end to end;
the [descriptor guide](DESCRIPTOR.md) and
[writing activity logic](ACTIVITY-LOGIC.md) cover the details.

## Before you start

- Python 3.10+ and a JDK.
- TIBCO BusinessWorks 6 and Business Studio for `build`, `install` and the
  Studio steps. Validation and generation work without them.
- The `palettekit` CLI, installed as described on the [home page](index.md#install).

Set `BW_HOME` to the TIBCO home that contains `bw/<version>` and `studio/`:

```bash
export BW_HOME=/path/to/tibco_home/bw6/6.12
palettekit doctor --bw-home "$BW_HOME"
```

In PowerShell, set it with `$env:BW_HOME = "C:\tibco\bw6\6.12"` instead.

## 1. Create the project

```bash
palettekit init my-tools --name MyTools --package com.acme.bw.mytools
cd my-tools
```

Which prints:

```console
--8<-- "docs/snippets/init.txt"
```

`init` writes `palette.yaml`, `README.md` and a user-owned
`logic/HelloSynchronousActivity.java`. The starter descriptor contains one
valid synchronous activity called `Hello`.

## 2. Shape the activity

Replace `palette.yaml` with this version. It renames the drawer, renames the
activity to `Greet`, adds a fault schema and renames the property:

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

The key blocks are `palette` (identity), `activities[].name` (activity type and
generated schema prefix), `kind` (`sync`, `async` or `starter`), `schema`
(`inline` or `dynamic`), `property` (a General-tab field) and
`input`/`output`/`fault` (the generated XSDs).

Validate it, then render the Eclipse projects:

```bash
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
```

```console
--8<-- "docs/snippets/tutorial-validate-generate.txt"
```

`generate` creates the design, model and runtime projects under
`build/workspace/` and a new `logic/GreetSynchronousActivity.java`. The
`Hello` file is now unused; delete it.

## 3. Write the logic

The new file is a stub that returns an empty output. Because `message` is a
required output field, **an unedited stub makes the activity fault at run
time** ("Required output field 'message' is not set"). Open
`logic/GreetSynchronousActivity.java` and replace the `execute()` method with:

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

`input` and `output` are typed; there is no XML to handle.
`activityConfig.getSalutation()` reads the General-tab property. Any exception
you throw becomes an activity fault. This file is yours: later builds never
overwrite it.

## 4. Build and install

```bash
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME" --no-install
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

`build` compiles the generated projects, publishes the p2 repository and
assembles the palette in `build/dist/`. `install` copies it into BW6, writes
the link file and p2-installs the design bundles into Studio.

## 5. See it in Studio

1. Restart Business Studio.
2. Create or open a BW application and a process.
3. Expand the **My Tools** drawer and drag **Greet** into the process.
4. Set **Salutation** in the General tab and map a string such as `"World"` to
   the **name** input in the Input tab.
5. Run the application. The activity's `message` output should be
   `Hello, World!`.

If the drawer does not appear, see
[troubleshooting](faq.md#palette-not-visible-in-studio-after-install).

## 6. Iterate

```bash
palettekit dev -d palette.yaml -o build --bw-home "$BW_HOME"
```

`dev` watches the descriptor, templates and `logic/`; every change rebuilds and
reinstalls the palette. Restart Studio after a cycle to pick up changed design
bundles. `--once` runs a single cycle.

## Next steps

- [Concepts](concepts.md) - palette, activity, starter, shared resource, schema
- [Examples](examples/index.md) - runnable palettes from one starter to a connector
- [Descriptor guide](DESCRIPTOR.md) - every supported key
- [Writing activity logic](ACTIVITY-LOGIC.md) - inputs, outputs, faults, async, starters
- [Running and testing](running-and-testing.md) - the pipeline, engine and tests
- [CLI reference](CLI.md) - every command and option
