# Studio UI sweep (Windows)

`tools/qa-studio-ui-windows/sweep.py` is the Windows counterpart of the
macOS sweep harness (`tools/qa-studio-ui-macos/run-all.sh`). It runs every
example palette in `tools/qa-studio-ui-macos/QUEUE.md` through the real
TIBCO Business Studio workbench with SWTBot, serially, one Studio session at a
time.

For each example it:

1. builds the palette from the repository descriptor into a private scratch
   directory under `%TEMP%`;
2. installs it into the isolated cached Studio copy (the real BW installation
   is never modified);
3. generates the demo BW workspace with `bwdesign` running from the copy;
4. runs each SWTBot test class against a fresh copy of that workspace;
5. uninstalls the palette from the copy again so display-name collisions
   (for example the two "API Connection" or "HTTP Connection" shared
   resources) cannot leak into another example.

## Requirements

- Windows with an interactive desktop session (SWT/SWTBot cannot drive Studio
  from a non-interactive service session).
- A real BW 6.12/6.13 installation passed with `--bw-home` or `BW_HOME`.
- No `TIBCOBusinessStudio`, `bwappnode`, `bwadmin` or `bwdesign` process
  running when the sweep starts (the sweep refuses to start otherwise).
- Java test sources are compiled with the JDK bundled in the installation
  (`tibcojre64/17`).

## Running

Full sweep of all 17 queue cases:

```powershell
python tools/qa-studio-ui-windows/sweep.py --bw-home <BW_HOME>
```

One example or case:

```powershell
python tools/qa-studio-ui-windows/sweep.py --bw-home <BW_HOME> --only inheritance
```

Provision the Studio copy and build the test bundle without launching Studio:

```powershell
python tools/qa-studio-ui-windows/sweep.py --bw-home <BW_HOME> --provision-only
```

| Option | Meaning |
|---|---|
| `--bw-home <dir>` | Real BW/Studio installation (default `BW_HOME`) |
| `--output <dir>` | Results directory (JUnit XML, Studio logs, `results.json`, `summary.txt`); default a fresh directory under `%TEMP%` |
| `--scratch <dir>` | Build/workspace scratch directory; default a fresh directory under `%TEMP%` |
| `--only <case>` | Run only this case or example (repeatable); matches `QUEUE.md` case names and example names |
| `--timeout <seconds>` | Timeout per Studio test session (default 900) |
| `--bwdesign-timeout <seconds>` | Timeout per `bwdesign` demo-generation session (default 900) |
| `--capture` | Set `UITEST_CAPTURE=true` to save docs screenshots |
| `--provision-only` | Provision the copy and build the test bundle, then exit |
| `--clean-scratch` | Delete the scratch directory after an all-pass sweep |

The sweep exits `0` only when every test run passed. Per-run output lives in
`<output>/<case>/<TestClass>/` (`junit.xml`, `studio.out.log`,
`studio.err.log`, screenshots when enabled), with the aggregate in
`<output>/results.json` and `<output>/summary.txt`.

## Isolation and safety

- The real installation is read-only: the sweep only reads it while the
  Studio copy is provisioned. Everything is built, installed and run inside
  `PALETTEKIT_STUDIO_UI_HOME` (default `~/.palettekit/studio-ui/<version>/`).
- The copy's launcher `.ini`, `config.ini`, p2 profile and BW wrappers
  (`.tra`), appnode domain configs and `thor.tra` are rewritten to point at
  the copy, so `bwdesign`/Studio started from it use the copy's JDK and
  Eclipse home.
- Studio/BW processes are checked before every launch; only process trees
  started by the sweep are stopped, by PID (`taskkill /PID <pid> /T /F`),
  never by image name.
- Each run gets a private `TEMP`/`TMP` directory, so concurrent palettekit,
  `bwdesign` or Studio/JVM runs cannot collide.

## Cases

The 17 queue cases map to 30 Studio test runs (some examples have a
palette-specific test plus the generic `ExampleUiTest`):

| # | Case | Example descriptor | Test classes |
|---|---|---|---|
| 1 | property-rules | `examples/property-rules/palette.yaml` | `PropertyRulesUiTest`, `ExampleUiTest` |
| 2 | custom-tab | `examples/custom-tab/palette.yaml` | `CustomTabUiTest`, `ExampleUiTest` |
| 3 | demo-tools | `examples/demo-tools/palette.yaml` | `DemoToolsUiTest`, `ExampleUiTest` |
| 4 | inheritance | `examples/inheritance/palette.yaml` | `InheritanceUiTest`, `ExampleUiTest` |
| 5 | multi-sr-demo | `examples/multi-sr-demo/palette.yaml` | `MultiSrDemoUiTest`, `ExampleUiTest` |
| 6 | graphql-connector | `examples/graphql-connector/palette.yaml` | `GraphQLConnectorUiTest`, `ExampleUiTest` |
| 7 | sdk-palette | `examples/sdk-palette/palette.yaml` | `SdkPaletteUiTest`, `ExampleUiTest` |
| 8 | multi-tools | `examples/multi-tools/palette.yaml` | `MultiToolsUiTest`, `ExampleUiTest` |
| 9 | multifile-descriptor | `examples/multifile-descriptor/palette.yaml` | `MultiFileDescriptorUiTest`, `ExampleUiTest` |
| 10 | schema-import | `examples/schema-import/palette.yaml` | `SchemaImportUiTest` |
| 11 | dynamic-schema | `examples/dynamic-schema/palette.yaml` | `DynamicSchemaUiTest`, `ExampleUiTest` |
| 12 | starter-only | `examples/starter-only/palette.yaml` | `StarterOnlyUiTest`, `ExampleUiTest` |
| 13 | async-activity | `examples/async-activity/palette.yaml` | `AsyncActivityUiTest`, `ExampleUiTest` |
| 14 | signalin-activity | `examples/signalin-activity/palette.yaml` | `SignalinActivityUiTest`, `ExampleUiTest` |
| 15 | sr-packs | `tools/qa-studio-ui-windows/fixtures/sr-packs-all/palette.yaml` | `SrPacksUiTest` |
| 16 | ui-showcase (SR editor) | `examples/ui-showcase/palette.yaml` | `ShowcaseClientUiTest` |
| 17 | ui-showcase (activity editor) | `examples/ui-showcase/palette.yaml` | `RunShowcaseUiTest` |

## Results

Full sweep on BW 6.12 (Windows), 30 Studio test runs: **30/30 pass**. The four
failures from the first complete sweep were all triaged as harness/test-data
issues (three platform-tab name assertions, one GraphQL Client binding), fixed
in the sweep test sources and re-run green.

| # | Example | Test class | Result | Note |
|---|---|---|---|---|
| 1 | property-rules | `PropertyRulesUiTest` | PASS | |
| 2 | property-rules | `ExampleUiTest` | PASS | |
| 3 | custom-tab | `CustomTabUiTest` | PASS | |
| 4 | custom-tab | `ExampleUiTest` | PASS | |
| 5 | demo-tools | `DemoToolsUiTest` | PASS | |
| 6 | demo-tools | `ExampleUiTest` | PASS | |
| 7 | inheritance | `InheritanceUiTest` | PASS | |
| 8 | inheritance | `ExampleUiTest` | PASS | |
| 9 | multi-sr-demo | `MultiSrDemoUiTest` | PASS | |
| 10 | multi-sr-demo | `ExampleUiTest` | PASS | |
| 11 | graphql-connector | `GraphQLConnectorUiTest` | PASS | binds the GraphQL Client instance the wizard created (backing instance rename) |
| 12 | graphql-connector | `ExampleUiTest` | PASS | |
| 13 | sdk-palette | `SdkPaletteUiTest` | PASS | |
| 14 | sdk-palette | `ExampleUiTest` | PASS | |
| 15 | multi-tools | `MultiToolsUiTest` | PASS | |
| 16 | multi-tools | `ExampleUiTest` | PASS | |
| 17 | multifile-descriptor | `MultiFileDescriptorUiTest` | PASS | |
| 18 | multifile-descriptor | `ExampleUiTest` | PASS | |
| 19 | schema-import | `SchemaImportUiTest` | PASS | |
| 20 | dynamic-schema | `DynamicSchemaUiTest` | PASS | |
| 21 | dynamic-schema | `ExampleUiTest` | PASS | |
| 22 | starter-only | `StarterOnlyUiTest` | PASS | after accepting the platform tab `Tags`/`OTel Attributes` names |
| 23 | starter-only | `ExampleUiTest` | PASS | |
| 24 | async-activity | `AsyncActivityUiTest` | PASS | same platform tab naming |
| 25 | async-activity | `ExampleUiTest` | PASS | |
| 26 | signalin-activity | `SignalinActivityUiTest` | PASS | same platform tab naming |
| 27 | signalin-activity | `ExampleUiTest` | PASS | |
| 28 | sr-packs | `SrPacksUiTest` | PASS | |
| 29 | ui-showcase (SR editor) | `ShowcaseClientUiTest` | PASS | |
| 30 | ui-showcase (activity editor) | `RunShowcaseUiTest` | PASS | |

## Notes

- **Platform tab name**: BW 6.12 labels TIBCO's tracing tab `Tags`; newer
  Studio versions call it `OTel Attributes`. `AbstractUiTest.normalizePlatformTabs`
  maps the old name so exact tab-list assertions accept either.
- **GraphQL `valuesFrom`**: the demo workspace already ships
  `graphqldemo.GraphQLClient` (`operations="value"`, the sample for a string
  field with no default), so the wizard-created instance is `GraphQLClient1`.
  The test now reads the created resource name from the shared-resource editor
  title (no hardcoded name) and binds the activity to that instance, so the
  `Operation Name` combo refreshes to `[opAlpha, opBeta]`. Earlier runs that
  bound the demo instance deterministically saw `[value, opAlpha]` (4/4 runs,
  142-144 s): a harness/test-data mismatch, not a defect in the generated
  `valuesFrom` refresh code.
- **p2 profile snapshots**: Studio can exit mid-write and leave a truncated
  `*.profile.gz` snapshot in the Studio copy. `palettekit.install` now skips
  unreadable snapshots and uses the newest readable one instead of failing
  every later install/uninstall with `EOFError`.
- **Demo generator**: shared-resource process properties are written as
  private (`sca-bpel:privateProperty="true"`); BW 6.12 rejects a public one
  with `TIBCO-BW-VALIDATION-500301`.

