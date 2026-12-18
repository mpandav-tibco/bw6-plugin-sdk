# Troubleshooting

Quick fixes for the problems palette authors hit most. Run
`palettekit doctor --bw-home "$BW_HOME"` first - it checks the BW home, the
palette link and the Studio p2 profile.

## The descriptor is invalid

`validate` (and every other command) prints one line starting with
`[palettekit] INVALID:` followed by the reason:

```console
--8<-- "docs/snippets/error-invalid-descriptor.txt"
```

| Message | Cause | Fix |
|---|---|---|
| `descriptor must declare at least one activity` | `activities` is missing or empty | add at least one activity |
| `field x: unsupported type 'notatype'` | typo or unsupported schema type | use one of the supported types in the [Descriptor reference](DESCRIPTOR.md#schema-fields) |
| `palette.name must be a valid identifier (letters/digits/underscore, no leading digit): None` | `palette.name` missing | add a `palette:` block with `name` and `package` |
| `activity names must be unique: ['A', 'A']` | two activities share a name | rename one - each activity gets its own Java package and palette entry |
| `failed to parse YAML: while parsing ... line N, column M` | YAML syntax/indentation error | fix the line the parser points at; use two-space indentation |
| `failed to parse YAML: [Errno 2] No such file or directory` | `-d` points at a missing file | check the path |

Quote values YAML would coerce: `default: "8.25"`, `default: "true"`,
`version: "1.0"`. Validate after every edit, or use the [designer](UI.md),
which refuses to save an invalid descriptor.

## `pass --bw-home (or set BW_HOME) to the BW6 installation`

`build`, `install`, `uninstall`, `repair`, `dev`, `engine` and `doctor` need the
TIBCO home that contains `bw/<version>` and `studio/`:

```console
--8<-- "docs/snippets/error-bw-home.txt"
```

```bash
export BW_HOME=/path/to/tibco_home/bw6/6.12    # PowerShell: $env:BW_HOME = "C:\tibco\bw6\6.12"
palettekit doctor --bw-home "$BW_HOME"
```

`validate`, `plan`, `generate`, `ui` and `schema` work without it.
`palettekit test` without a BW installation is not an error - it prints
Maven/Studio instructions instead.

## Palette not visible in Studio after install

1. **Restart Studio.** Palette link files are read at startup.
2. **Did the Studio step run?** `install --no-studio` stops before the p2
   installation; re-run plain `palettekit install`.
3. **Check the installation:** `palettekit doctor --bw-home "$BW_HOME"`
   verifies the palette link, the palette directory and `lib/bwextension.ini`.
4. **Repair a partial install:** `palettekit repair -d palette.yaml -o build
   --bw-home "$BW_HOME"` restores missing files/link and reinstalls missing p2
   units. Details are in `bw/palettes/<palette>/install-report.json`.
5. **Right drawer?** The drawer is named after `palette.displayName` (**My
   Tools** in the [tutorial](tutorial.md)), not the descriptor file name.
6. **Old code still running?** p2 keys by version. Rebuild (a new timestamp
   qualifier is generated), reinstall and restart Studio.

## Build and runtime errors

| Symptom | Cause | Fix |
|---|---|---|
| `No ComponentFactory found for activity type ...` | SCR factory PID does not use the TIBCO prefix | keep `com.tibco.bw.palette.<palette>.<Activity>` as the factory PID |
| Launch configuration misses the palette bundles | Studio runtime target is stale | run `palettekit install` again; it refreshes the target and launch configuration |
| `Duplicate definition of element {...}` | duplicate XSD element | check custom XSD edits; the generator emits one definition per descriptor element |
| `prefix cannot be "null" when creating a QName` | genxdm element built with a null prefix | pass `""` for unqualified elements |
| Invalid conversion from string to int/decimal/boolean | literal text mapped to typed XSD elements | use `xs:int()`, `xs:decimal()`, `xs:boolean()` in the mapping |
| `NullPointerException: ... "eAttributes" is null` during activity init | process saved against an older activity model | delete and re-import a fresh sample application |

## Shared resource configuration

- **Create the resource first.** In a BW project: *Shared Resources -> New*,
  pick your resource, fill it in. Then bind it in the activity's General tab.
- **The activity needs the binding.** The descriptor must declare
  `resource: <ResourceName>` on the activity.
- **A field is missing from the resource UI.** Another field may control it:
  `visibleWhen` hides it, `enabledWhen` disables it, `requiredWhen` adds ` *`.
  `hidden: true` means it is intentionally not rendered.
- **Native resource viewers are empty.** `resourceType`/`resourceViewer:
  resource` needs an existing BW resource of that type; `resourceViewer:
  identity` needs an Identity Provider.
- **Input/Output Editor selection does not change runtime behavior.** The
  chosen QName is design-time only - the runtime activity must honour it.

See [UI Showcase](examples/ui-showcase.md) for every field key.

## Engine does not start

- **It needs BW.** The engine launches a real BusinessWorks installation; set
  `BW_HOME` and pass a Studio workspace. `palettekit test` printing
  Maven/Studio instructions means no BW installation was found - that is the
  documented fallback, not a crash.
- **Port 8090 is taken.** Add `--port 8095`.
- **Stale launch configuration.** Rerun a BW Application launch in Studio, or
  drop `--studio-launch` so the engine assembles its own configuration.
- **Timeout.** Cold start takes tens of seconds; raise `--timeout`.
- **Use BW's bundled JRE.** Do not point the engine at an unrelated JDK.
- **Read the log.** Use `--config-dir` or `--keep-config` to keep it.
- Exit codes: `0` started, `1` application did not start, `2` configuration or
  test error, `130` interrupted.

## Windows path issues

Windows 11 is validated against BW 6.12 HF05 for the CLI pipeline (`validate`,
`plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev`), Studio
and a real local AppNode, and against BW 6.13 for the headless engine; see the
[support matrix](support-matrix.md#platforms) for what is verified where. macOS
is not verified. If you are on Windows:

- Quote paths with spaces: `--bw-home "C:\Program Files\tibco\..."`.
- Use `$env:BW_HOME = "..."` in PowerShell, `set BW_HOME=...` in cmd.
- Prefer forward slashes in descriptor `ref:` paths - YAML treats backslashes
  as escapes.
- Keep the output directory short (`-o C:\build`) to avoid long-path issues.

## Repair a partial install

`palettekit install` copies palette files atomically where possible, but Studio
installation uses Eclipse p2, whose profile changes are not fully
transactional. `palettekit repair` reconciles the state:

```bash
palettekit repair -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit repair -d palette.yaml -o build --bw-home "$BW_HOME" --json
```

It checks the palette directory, the palette link and the expected feature IUs,
restores missing files/link from `build/dist/palette/<version>`, and reinstalls
missing p2 units. If it reports `manual_repair_required`, read
`bw/palettes/<palette>/install-report.json`, rebuild and re-run install; the
report keeps `previous_repo` and `previous_ius` for a p2 rollback. Always keep
`build/dist/palette/<version>/p2repos` for repair and rollback.

## Where to get help

- Search the docs: [Concepts](concepts.md), [Tutorial](tutorial.md),
  [Descriptor guide](DESCRIPTOR.md), [Examples](examples/index.md),
  [CLI reference](CLI.md), [Support matrix](support-matrix.md).
- `palettekit <command> --help` for command options.
- `palettekit doctor --bw-home "$BW_HOME"` (add `--json` for automation).
- Open an issue at
  [github.com/mpandav-tibco/bw6-plugin-sdk/issues](https://github.com/mpandav-tibco/bw6-plugin-sdk/issues)
  with the command, descriptor excerpt, full error output, `doctor` output, OS
  and BW/Studio versions, and the engine log if relevant.
