# API Connection Shared Resource (Hand-Written, No Descriptor)

This folder is a **reference example, not a PaletteKit palette**. It is a
complete BusinessWorks 6 shared-resource plug-in — design, model and runtime
bundles — written by hand in Java and built by its own
[`build.py`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sharedresource-apiconnection/build.py)
script. There is intentionally **no `palette.yaml` and no `logic/`** here, so
`palettekit validate`, `plan` and `generate` do not apply. Read it to see,
line by line, the EMF model, wizard and runtime factory that PaletteKit would
otherwise generate for you from a descriptor — then use the descriptor-driven
examples ([Multi Shared Resource Demo](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-sr-demo/),
[GraphQL Connector](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/graphql-connector/))
for anything you actually build.

A **shared resource** is a reusable configuration object in a BW project (here:
an API base URL, an API key and a timeout) created once and bound to
activities by name. A **palette** is the installable plugin Studio shows in
its palette view. This example ships only a shared resource — no activities —
so there is nothing to drag onto a process; you verify it by creating
instances in Studio.

## Use case

Before PaletteKit, a team wrote a custom BW shared resource the long way: an
EMF `.ecore` model with hand-checked-in generated Java, a Studio wizard, and
a runtime factory registering the resource as an OSGi service. This example
keeps one such plug-in intact so newcomers can see what the generated code in
a descriptor-built palette corresponds to — and so maintainers can compare
behaviour. The "API Connection" it configures is deliberately minimal:
`baseUrl`, `apiKey`, `timeout`. A team adopting this folder today would
instead write those three fields in a `palette.yaml` and let the generator
write the model and editor (see "What the descriptor version looks like"
below).

## What you will learn

- The anatomy of a hand-written BW shared-resource plug-in: model, design
  (wizard), runtime (factory + resource), and how `build.py` compiles,
  jars, publishes a p2 repository and installs it — the same stages
  `palettekit build`/`install` perform for descriptor palettes, compare
  [concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/).
- How a resource type is identified everywhere by one QName
  (`{http://ns.acme.com/bw/sharedresource/apiconnection}ApiConnection`) and
  one file extension (`apiconnectionResource`).
- How runtime code receives configuration: the factory reads a
  `SharedResourceContext` map and hands out a plain `ApiConnectionResource`
  (`getBaseUrl()`, `getApiKey()`, `getTimeout()`) as an OSGi service —
  compare the descriptor equivalent, where the same getters are generated
  for you ([shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)).
- Why you would normally *not* build a palette this way any more.

## Before you start

- TIBCO BusinessWorks 6 (6.12 or 6.13; verified assembly below used 6.13)
  and Business Studio, for compiling against the BW jars and for the
  optional install step.
- Python 3.10 or newer (only to run `build.py`, which imports PaletteKit's
  BW-path helpers — run it from a repository checkout).
- `BW_HOME` pointing at your BW installation (the folder containing `bw/`
  and `studio/`). On the verification machine: `C:/tibco/bw6/6.13`.
- About 20 minutes of reading; the assembly step takes a couple of minutes.

```powershell
# Windows PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Git Bash (Windows) and macOS/Linux
export BW_HOME="C:/tibco/bw6/6.13"   # your TIBCO installation
```

## The files in this example

```text
sharedresource-apiconnection/
  build.py          compiles, jars, publishes p2 + installs (you run it; do not edit casually)
  model/            EMF model: ApiConnection EClass + checked-in generated Java (hand-written folder)
    model/*.ecore, *.genmodel     the model definition
    src/.../apiconnection/        interfaces + impl + factory + package (generated once, checked in)
  design/
    plugin.xml, META-INF/         Studio extension points
    icons/obj16, obj48/           wizard/editor icons
    src/.../design/wizard/ApiConnectionWizard.java   the creation wizard (edit)
  runtime/
    OSGI-INF/apiconnectionfactory.xml   SCR component registration
    src/.../runtime/
      ApiConnectionResource.java          runtime interface: getBaseUrl/getApiKey/getTimeout (edit)
      ApiConnectionResourceFactory.java   SharedResourceFactory: registers the resource (edit)
      ApiConnectionResourceImpl.java      reads the config map into fields (edit)
  README.md         this guide (you read it)
  build/dist/       output of build.py — generated, recreated each run
  */bin/            compiled classes, rewritten by build.py on every run
```

Unlike descriptor examples there is no clean "yours vs generated" split:
`model/src/` is EMF-generated Java that someone generated once and checked
in; `design/` and `runtime/` sources are hand-written. `build.py` deletes
and recreates `model/bin`, `design/bin`, `runtime/bin` and `build/dist/`
each run — expect those folders to change after a build.

## Step 1 - Understand the descriptor

There is no descriptor. The equivalent information is spread over three
places — read them in this order and notice how much of it a
`palette.yaml` would collapse into one `fields:` list.

**Model** —
[`model/model/apiconnection.sharedresource.ecore`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sharedresource-apiconnection/model/model/apiconnection.sharedresource.ecore)
declares one class, `ApiConnection`, with three attributes. The checked-in
Java under `model/src/.../apiconnection/` is the EMF output for it:
`ApiConnection` (interface with `getBaseUrl`/`getApiKey`/`getTimeout`),
`ApiconnectionPackage`, `ApiconnectionFactory`, and the `impl`/`util`
classes. Nothing here is maintained by hand — if you change the `.ecore`,
you regenerate this Java with EMF tooling.

**Design (the Studio wizard)** —
[`ApiConnectionWizard.java`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sharedresource-apiconnection/design/src/com/acme/bw/sharedresource/apiconnection/design/wizard/ApiConnectionWizard.java)
extends BW's `SharedResourceWizard`. The methods that matter:

```java
protected String getFileExtension() { return "apiconnectionResource"; }
protected QName getType() { return new QName(TYPE_NAMESPACE, "ApiConnection"); }
protected EObject createConfigurationModelInstance() {
    ApiConnection connection = ApiconnectionFactory.eINSTANCE.createApiConnection();
    connection.setBaseUrl("http://localhost:8080");
    connection.setTimeout(30000);
    return connection;
}
```

The type QName + file extension are how Studio knows this wizard creates
`.apiconnectionResource` files; the defaults (`http://localhost:8080`,
`30000`) seed a new instance. `design/plugin.xml` registers the wizard and
the resource's property type and navigator entry.

**Runtime** — `ApiConnectionResourceFactory.create(context)` builds an
`ApiConnectionResourceImpl` from `context.getSharedResourceConfiguration()`
(a plain map with `baseUrl`/`apiKey`/`timeout` entries; note the impl
parses the timeout from a string with a `30000` fallback and *never logs the
API key* — its `toString()` omits it), registers it as an OSGi service under
its type QName, and returns a `ResourceDependencyHandler`. Activities bind
to that service by type/name and call `getBaseUrl()` etc. The SCR descriptor
`runtime/OSGI-INF/apiconnectionfactory.xml` declares the factory component.

### What the descriptor version looks like

The same resource as a descriptor fragment (for comparison — not a file in
this folder):

```yaml
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, label: Base URL, default: "http://localhost:8080" }
      - { name: apiKey, type: password, label: API Key }
      - { name: timeout, type: int, label: Timeout, default: "30000" }
```

PaletteKit would generate the model, the editor sections, the runtime
factory and the password decryption from this; you would only write
activity logic that reads the getters. That is the trade this example
exists to show.

## Step 2 - Validate and plan

Not applicable — there is no descriptor, and running
`palettekit validate -d examples/sharedresource-apiconnection/palette.yaml`
fails because the file does not exist. The pre-flight check for this
example is that BW_HOME resolves and the script's imports work (it imports
`_bw_paths`, `_classpath` and `_run_p2` from `palettekit.build`, so run it
from the repository root, not from a copied-out folder). Two bugs that used
to bite here were fixed in `build.py` while verifying this guide: the
script now requires `--bw-home` or `$BW_HOME` instead of defaulting to one
developer's home directory, and it finds the shared-resource runtime jar
under `bw/<version>/system/shared/` as well as `system/hotfix/shared/`
(6.13 uses the former).

## Step 3 - Generate

Not applicable: nothing is generated from a descriptor. The checked-in
`model/src/` Java *was* generated once by EMF from
`model/model/*.ecore` and is treated as source from then on. If that fact
surprises you, you have understood the main cost of the hand-written
approach.

## Step 4 - Write the activity logic

There are no activities in this folder, so there is no `execute()` to
write. The "logic" is the runtime pair:

- `ApiConnectionResourceImpl` — copy values out of the configuration map
  into final fields, with tolerant parsing (`String.valueOf`, a numeric
  fallback). This is the pattern to copy when a value may be missing.
- `ApiConnectionResourceFactory` — create the resource, register it as an
  OSGi service (`resource.type` = the type QName, `resource.name` = the
  instance name from the context), build the dependency handler, and
  unregister on delete.

In a descriptor-built palette both files are generated; in this folder they
are the lesson. A real consumer activity would declare BW's `@Property`
injection for `ApiConnectionResource` and call its getters — that activity
is deliberately out of scope here.

## Step 5 - Build

Assembly only (no BW installation changes):

```bash
python examples/sharedresource-apiconnection/build.py --bw-home "$BW_HOME" --no-install
```

Real output captured in a temporary copy of the folder (BW 6.13):

```console
Generating metadata for ..
  Generation completed with success [0 seconds].
[api-connection] assembled only (--no-install): bundles and p2 repo under <workdir>/build/dist
Note: .../ApiConnectionWizard.java uses or overrides a deprecated API.
Note: .../ApiConnectionResourceFactory.java uses unchecked or unsafe operations.
```

Exit code 0. `build.py` compiles the three bundles with `javac` (through an
argument file — the full BW classpath is thousands of jars and does not fit
a Windows command line), creates jars under `build/dist/{design,runtime}/plugins/`
(`com.acme.bw.sharedresource.apiconnection.{model,design,runtime}_1.0.0.jar`),
writes feature projects and publishes a p2 repository under
`build/dist/p2repos/`. The two `Note:` lines are compiler advisories about
the checked-in sources, not errors. `--no-install` stops there: it does not
copy into `$BW_HOME`, write any `.link` file, or touch Studio (verified:
no `bw/palettes/apiconnection` directory was created).

## Step 6 - Install

> The install step was **not run by the author of this guide** (Studio was
> in use on the verification machine). Documented from the script itself:

```bash
python examples/sharedresource-apiconnection/build.py --bw-home "$BW_HOME"
```

**Close Business Studio first.** Without `--no-install`, the script copies
the runtime jars and features into `$BW_HOME/bw/palettes/apiconnection/1.0.0`,
writes `lib/bwextension.ini`, writes the link file
`$BW_HOME/bw/<version>/ext/palettes/com.acme.bw.sharedresource.apiconnection.link`,
and p2-installs the model/design features into Studio's profile. It prints
`[api-connection] palette at <BW_HOME>/bw/palettes/apiconnection/1.0.0` on
success. Restart Studio afterwards and verify by creating an **API
Connection** shared resource in a BW project (Step 7).

## Step 7 - Use it in BusinessWorks Studio

> The Studio clicks below were **not verified by the author of this guide**.
> Wording follows the documented standard flow and the original example
> notes.

1. Restart Business Studio after Step 6.
2. In a BW project, create a shared resource of type **API Connection**
   (the wizard title is "Create API Connection"); it asks for base URL, API
   key and timeout, seeded with `http://localhost:8080` and `30000`.
3. A file named `*.apiconnectionResource` appears in the project. Create a
   second instance with a different base URL to confirm both can coexist —
   instances are distinguished by file/name, activities bind one by name.
4. There is no activity in this plug-in to drag, so there is nothing to run;
   verification ends at "the wizard opens, values save into the
   `.apiconnectionResource` file". Binding an activity to it is shown by
   the descriptor examples instead.

Known gotcha: after installing a new palette/resource plug-in, a run can
report `Missing Constraint: Require-Capability com.tibco.bw.palette`.
Delete the old BWApplication run configuration (**Run > Run
Configurations**) and run again.

## Step 8 - Generate and run a demo application (optional)

Not applicable: there is no palette descriptor, no activities and no demo
application, and `palettekit test` needs a descriptor. The descriptor
equivalent in Step 1 can be dropped into any example palette and tested
that way.

## Try it yourself

1. **Change a wizard default.** Edit `createConfigurationModelInstance()`
   to seed `https://api.example.com`, re-run Step 5, reinstall (Step 6),
   restart Studio, create a new API Connection: the base URL field starts
   at the new value. Existing instances are untouched.
2. **Add a field the long way.** Add a `region` attribute to the `.ecore`,
   regenerate the model Java with EMF, extend `ApiConnectionResource` and
   `ApiConnectionResourceImpl` (read `region` from the config map with a
   fallback, like `timeout`). Note how many files changed — then write the
   same field in the Step 1 descriptor snippet and compare.
3. **Fail the build on purpose.** Temporarily rename
   `com.tibco.bw.sharedresource.runtime` jar lookup by pointing
   `--bw-home` at a non-BW folder: the script now exits with
   "com.tibco.bw.sharedresource.runtime jar not found under BW_HOME"
   instead of a raw `StopIteration`.
4. **Inspect the p2 output.** After Step 5, open
   `build/dist/p2repos/plugins/` and confirm the design and model jars are
   there while the runtime jar travels separately under
   `build/dist/runtime/plugins/` (Studio needs design+model; the engine
   needs runtime+model).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `palettekit validate` says the descriptor does not exist | By design — this folder has no `palette.yaml` | Use `build.py` (Step 5); use a descriptor example for new work |
| `--bw-home is required (or set BW_HOME)` | Neither flag nor environment set | Pass `--bw-home "$BW_HOME"` or set `BW_HOME` first (Step "Before you start") |
| `FileNotFoundError: [WinError 206] The filename or extension is too long` (older script) | The full BW classpath (thousands of jars) was passed on the `javac` command line | Fixed: the script now passes javac an argument file. Update `build.py` if you see this |
| `StopIteration` finding the shared-resource runtime jar (older script) | The script only looked under `system/hotfix/shared/`; BW 6.13 ships it under `system/shared/` | Fixed: both locations are searched |
| API Connection type missing in Studio after install | Studio was open during install, or not restarted after | Close Studio, install, restart Studio |
| Run reports `Missing Constraint: Require-Capability com.tibco.bw.palette` | Stale BWApplication run configuration | **Run > Run Configurations**: delete the old configuration, run again |
| `git status` shows changes under `model/bin`, `design/bin`, `build/` after a build | `build.py` recreates compiled classes and `build/dist/` in place | Expected; do not hand-edit `bin/`, and review before committing any of it |
| Import error for `palettekit.build` | Script run outside a repository checkout (it inserts the repo root relative to its own location) | Run from the repository root as documented |

## Next steps

- [Multi Shared Resource Demo](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-sr-demo/)
  — the same ApiConnection idea as a descriptor, with two resources bound to
  activities.
- [UI Showcase](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/ui-showcase/)
  — the generated equivalent of the hand-written wizard, for every field type.
- [Concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/) and
  the [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
  for the supported path.
