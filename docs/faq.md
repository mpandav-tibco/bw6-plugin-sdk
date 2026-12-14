# FAQ and common errors

Quick fixes for the problems new palette authors hit most. For a partially
installed Studio, the [Troubleshooting runbook](install-repair-runbook.md) goes
deeper.

## The descriptor is invalid

`validate` (and every other command) prints one line starting with
`[palettekit] INVALID:` followed by the reason:

| Message | Cause | Fix |
|---|---|---|
| `descriptor must declare at least one activity` | `activities` is missing or empty | add at least one activity |
| `field x: unsupported type 'notatype'` | typo or unsupported schema type | use one of the supported types in the [Descriptor reference](DESCRIPTOR.md#schema-fields) |
| `palette.name must be a valid identifier (letters/digits/underscore, no leading digit): None` | `palette.name` missing | add a `palette:` block with `name` and `package` |
| `activity names must be unique: ['A', 'A']` | two activities share a name | rename one - each activity becomes its own bundles |
| `failed to parse YAML: while parsing ... line N, column M` | YAML syntax/indentation error | fix the line the parser points at; use two-space indentation |
| `failed to parse YAML: [Errno 2] No such file or directory` | `-d` points at a missing file | check the path |

Tips:

- Quote values YAML would coerce: `default: "8.25"`, `default: "true"`,
  `version: "1.0"`.
- Keep list items aligned under their key; a stray space changes the nesting.
- Validate after every edit: `palettekit validate -d palette.yaml`.
- Prefer the [designer](UI.md) for big edits - it refuses to save an invalid
  descriptor and shows the parser error.
- For editor autocomplete, generate the JSON Schema:
  `palettekit schema -o palette.schema.json`.

## `pass --bw-home (or set BW_HOME) to the BW6 installation`

`build`, `install`, `uninstall`, `repair`, `dev`, `engine` and `doctor` need the
TIBCO home. It is the directory that contains `bw/<version>` and `studio/`:

```bash
export BW_HOME=/path/to/tibco_home/bw6/6.12
palettekit doctor --bw-home "$BW_HOME"
```

or pass it per command: `--bw-home "$BW_HOME"`.

- PowerShell: `$env:BW_HOME = "C:\tibco\tibco_home\bw6\6.12"`
- cmd: `set BW_HOME=C:\tibco\tibco_home\bw6\6.12`

`validate`, `plan`, `generate`, `ui` and `schema` work without it. `palettekit
test` without a BW installation is not an error - it prints Maven/Studio
instructions instead.

## Palette not visible in Studio after install

Work through this list in order:

1. **Restart Studio.** Palette link files are read at startup.
2. **Did the Studio step run?** `install --no-studio` stops before the p2
   installation - the drawer needs the design bundles. Re-run plain
   `palettekit install`.
3. **Check the installation:**
   ```bash
   palettekit doctor --bw-home "$BW_HOME"
   ```
   It verifies the palette link, the palette directory and
   `lib/bwextension.ini`.
4. **Repair a partial install:**
   ```bash
   palettekit repair -d palette.yaml -o build --bw-home "$BW_HOME"
   ```
   It restores missing files/link and reinstalls missing p2 units from the
   built palette. Details are in `bw/palettes/<palette>/install-report.json`.
5. **Right drawer?** The drawer is named after `palette.displayName`
   (**My Tools** in the [tutorial](tutorial.md)), not the descriptor file name.
6. **Old code still running?** p2 keys by version. Rebuild (a new timestamp
   qualifier is generated) and reinstall, then restart Studio.
7. **Activity missing at runtime only?** Check `lib/bwextension.ini` exists in
   the installed palette (`doctor` checks it), then reinstall.

## Shared resource configuration

- **Create the resource first.** In a BW project: *Shared Resources -> New*,
  pick your resource, fill it in. Then bind it in the activity's General tab.
- **The activity needs the binding.** The descriptor must declare
  `resource: <ResourceName>` on the activity, otherwise there is nothing to
  select.
- **A field is missing from the resource UI.** It may be controlled by another
  field: `visibleWhen` hides it, `enabledWhen` disables it, `requiredWhen` only
  adds ` *`. Toggle the controlling field. `hidden: true` means it is
  intentionally not rendered (the value still exists in the EMF model).
- **Native resource viewers are empty.** `resourceType`/`resourceViewer:
  resource` needs an existing BW resource of that type (for example an SSL
  Client); `resourceViewer: identity` needs an Identity Provider.
- **Module property marker?** `moduleProperty: false` removes the marker from a
  field; the default is a module-property-backed control.
- **Input/Output Editor selection does not change runtime behavior.** The
  chosen QName is design-time only - the runtime activity must honour it.
- The configured values live in the shared-resource file in the BW project,
  not in the activity.

See [UI Showcase](examples/ui-showcase.md) for every field key and
[GraphQL Connector](examples/graphql-connector.md) for a realistic resource.

## Studio run reports unresolved bundles

Running a process with **Run As > BW Application** opens a *Validation* dialog
("The following problems were detected"), or the Console prints
`Could not resolve module` / `Bundle ... was not resolved`.

### `Missing Constraint: Require-Bundle: com.tibco.bw.design` (your palette's `...design` bundle)

Typical dialog:

```
com.acme.bw.demotools.palette.demotools.design
  Missing Constraint: Require-Bundle: com.tibco.bw.design; bundle-version="[6.0.0,7.0.0)"
  Missing Constraint: Require-Bundle: com.tibco.bw.model.eclipse; ...
  Missing Constraint: Require-Bundle: com.tibco.amf.sca.model.validation; ...
```

**Cause.** The `...design` bundle is the *Studio* half of the palette (palette
drawer, property sections, wizards). It needs Studio-only plugins that do not
exist in a BW runtime, so it can never resolve in a *BW Application* launch. It
ends up in the launch when the generated palette projects (`build/workspace/*`
or `demo/studio-projects/*`) are imported into the same workspace and the
launch's **Add new workspace bundles to this launch configuration
automatically** option is on.

**Fix.**

1. Close the dialog with **Cancel**.
2. Remove the generated palette projects from the workspace (*Delete*, keep the
   files on disk). Keep only your application projects, for example
   `PriceOrderDemo` and `PriceOrderDemo.application`. The installed palette
   supplies the runtime bundles, so nothing else is needed.
3. Open **Run > Debug Configurations > BusinessWorks Application > Bundles**
   and press **Restore Defaults**, or delete the configuration and run again.

If you do want the generated projects in the workspace (to work on the
Eclipse code), untick the `...design` project on the **Bundles** tab so only
the model and runtime projects are launched.

### REST / SOAP binding bundles unresolved

`com.tibco.bw.binding.rest.runtime` and `com.tibco.bw.binding.soap.axis2.runtime`
may be listed with `Missing Constraint: Import-Package:
com.tibco.amf.sca.model.componenttype`. These are TIBCO's own bundles, not
generated by PaletteKit, and PaletteKit does not use them. They are the same
messages for any palette. Removing them from a headless engine configuration
did not change whether the demo application started (see the
[support matrix](support-matrix.md#limitations)); treat them as unrelated to
your palette unless your own process uses a REST or SOAP binding.

### The application stays in `Deploying`

If the Console shows the application in `Deploying: creating bw-application`
and never prints `Started BW Application`, check first that the *Validation*
dialog above is clean, then `lr`/`la` in the OSGi console for unresolved
bundles of **your** palette. On Windows 11 the headless engine has a known open
issue with exactly this state; the support matrix describes what was ruled out.

## Engine does not start

- **It needs BW.** The engine launches a real BusinessWorks installation; set
  `BW_HOME` and pass a Studio workspace. `palettekit test` printing Maven/Studio
  instructions instead of running means no BW installation was found - that is
  the documented fallback, not a crash.
- **Port 8090 is taken.** Studio or a mock server may be using it: add
  `--port 8095`.
- **Stale launch configuration.** If Studio's `BWApplication.launch` is out of
  date, rerun a BW Application launch in Studio, or drop `--studio-launch` so
  the engine assembles its own configuration.
- **Timeout.** Cold start takes tens of seconds; raise `--timeout`.
- **Use BW's bundled JRE.** Do not point the engine at an unrelated JDK - the
  Java 17 `--add-opens` flags from the BW launch template matter.
- **Read the log.** It is under the config directory (a temp dir by default);
  use `--config-dir` or `--keep-config` to keep it.
- Exit codes: `0` started, `1` application did not start, `2` configuration or
  test error, `130` interrupted.

[Running and testing](running-and-testing.md#running-the-engine-directly) has
the full option list.

## Windows path issues

Windows 11 is validated for the CLI pipeline (`validate`, `plan`, `generate`,
`build`, `install`, `repair`, `uninstall`, `dev`) against BW 6.12 hotfix 4, but
the headless engine does not run there yet; macOS aarch64 is the fully
validated platform and Linux runs the unit tests in CI
([support matrix](support-matrix.md#platforms)). If you are on Windows:

- Quote every path that contains spaces:
  `--bw-home "C:\Program Files\tibco\..."`.
- Use the right environment syntax: `$env:BW_HOME = "..."` in PowerShell,
  `set BW_HOME=...` in cmd. The CLI reads the same `BW_HOME` variable.
- Prefer forward slashes in descriptor `ref:` paths
  (`ref: ./activities/call-api.yaml`) - YAML treats backslashes as escapes.
- Keep the output directory short (`-o C:\build`) to avoid long-path issues.
- If a build or engine run fails only on Windows, try the same command under
  WSL or a Linux/macOS machine to separate a path problem from a code problem.

## Where to get help

- **Search the docs:** [Concepts](concepts.md), [Tutorial](tutorial.md),
  [Descriptor reference](DESCRIPTOR.md), [Designer UI](UI.md),
  [Examples](examples/index.md), [Running and testing](running-and-testing.md),
  [CLI reference](CLI.md), [Support matrix](support-matrix.md).
- **CLI help:** `palettekit <command> --help`.
- **Diagnose the install:** `palettekit doctor --bw-home "$BW_HOME"` (add
  `--json` for automation).
- **Open an issue:**
  [github.com/mpandav-tibco/bw6-plugin-sdk/issues](https://github.com/mpandav-tibco/bw6-plugin-sdk/issues).
  Include the command you ran, the descriptor (or the relevant excerpt), the
  full error output, `doctor` output, your OS and BW/Studio versions, and the
  engine log if the engine is involved.
