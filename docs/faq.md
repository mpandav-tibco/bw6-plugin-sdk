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
| `activity names must be unique: ['A', 'A']` | two activities share a name | rename one - each activity gets its own Java package and palette entry |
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

## Build and runtime errors

| Symptom | Cause | Fix |
|---|---|---|
| `No ComponentFactory found for activity type ...` | SCR factory PID does not use the TIBCO prefix | keep `com.tibco.bw.palette.<palette>.<Activity>` as the factory PID |
| Launch configuration misses the palette's bundles | Studio runtime target is stale | run `palettekit install` again (it refreshes the target and launch configuration) |
| `Duplicate definition of element {...}` | duplicate XSD element | the schema generator emits one definition per descriptor element; check custom XSD edits |
| `prefix cannot be "null" when creating a QName` | genxdm element built with a null prefix | pass `""` for unqualified elements |
| Invalid conversion from string to int/decimal/boolean | literal text mapped to typed XSD elements | use `xs:int()`, `xs:decimal()`, `xs:boolean()` in the mapping |
| `NullPointerException: ... "eAttributes" is null` during activity init | the process was saved against an older activity model | delete and re-import a fresh sample application |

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
  module-access settings from the BW launch template matter.
- **Read the log.** It is under the config directory (a temp dir by default);
  use `--config-dir` or `--keep-config` to keep it.
- Exit codes: `0` started, `1` application did not start, `2` configuration or
  test error, `130` interrupted.

[Running and testing](running-and-testing.md#running-the-engine-directly) has
the full option list.

## Windows path issues

Windows 11 is validated against BW 6.12 HF05 for the CLI pipeline (`validate`,
`plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev`), Studio
and a real local AppNode, and against BW 6.13 for the headless engine; see the
[support matrix](support-matrix.md#platforms) for what is verified where. macOS
is not verified. If you are on Windows:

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
