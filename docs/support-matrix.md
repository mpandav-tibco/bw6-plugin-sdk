# PaletteKit support matrix

What the prototype supports today, and where validation stops. The target is a descriptor-driven SDK for building BW6 custom palettes/plugins as a simplification of the PDK.

## Platforms

| Platform | What is verified |
|---|---|
| macOS (aarch64) | BW 6.12 / Business Studio 4.0 end to end: build, install, Studio and the headless engine |
| Windows 11 | The CLI pipeline against BW 6.12 hotfix 4: `validate`, `plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev` (rebuild/reinstall only). The headless engine is not working yet, see Limitations |
| Linux | Unit tests in CI |

Real BW Studio install E2E validation is environment-dependent (on-prem/gated).

## Supported

| Area | Support |
|---|---|
| BW6 | 6.x, version auto-detected from the TIBCO/BW home; validated on BW 6.12 (6.13 console differences are listed under Limitations) |
| OS | macOS aarch64 (validated end to end), Windows 11 (CLI pipeline) and Linux (unit tests in CI) - see Platforms |
| Activity kinds | `sync`, `async`, `starter` (event source) |
| Schema modes | `inline` and `dynamic` (Input/Output Editor tabs) |
| Activities per palette | multiple; each generated as its own bundle set and merged |
| Shared resources | multiple per palette; model/design/runtime/features generated; activities can bind them by name, and fields can reference native BW resources |
| Shared-resource field types | string, password, int, long, short, boolean, float, double, decimal, object, array, file |
| Shared-resource features | default, label, tooltip, required/optional, moduleProperty, enum, section, control, hidden, placeholder, readOnly, priority, columns, group, valueMap, resource reference, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation |
| Activity properties | General and Advanced tabs; text, password, combo, checkbox, radio (see Limitations) |
| Descriptors | single-file and multi-file (`ref`) composition, `schemaVersion: 1` |
| Commands | `init`, `validate`, `plan`, `generate`, `build`, `install`, `uninstall`, `repair`, `dev` (watch/rebuild only), `engine`, `test`, `ui`, `doctor`, `clean`, `schema`, `reference` |
| Headless engine | sync/starter/async activities, shared resources, `.bwt` suites, OSGi console, clean exit, JUnit 5 extension |
| Demo app generation | `palettekit test --generate-demo` drives `bwdesign` to create the BW module/application, process, `.bwp` and `.bwt`, validate the app and optionally export an EAR (the palette must be installed in Studio) |

## Limitations

These are the current limits; open work is in the [SDK roadmap](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/SDK.md#roadmap).

- **Activity logic.** `sync` activities have typed input/output and a user-owned
  class under `logic/` ([guide](ACTIVITY-LOGIC.md)); `async` and `starter`
  activities get a user-owned skeleton on the raw BW runtime API. The generated
  reader/writer is verified on Windows by compiling against BW 6.12 and by
  running it against the genxdm DOM bridge; running an activity inside the
  engine is not possible on Windows (see the headless-engine limit below).

- **Studio run coverage.** Sync activities are validated in Studio;
  multi-activity starter/async palettes are verified in the headless engine but
  still need the full Studio run matrix.
- **Activity property UI.** General/Advanced tabs generate text, password, combo,
  checkbox and radio controls. Shared-resource fields additionally generate
  spinner, key/value table and file controls plus
  `visibleWhen`/`enabledWhen`/`requiredWhen` rules. Property-level rules are
  parsed but not generated, and rules cannot cross sections.
- **Demo app generation.** `bwdesign` creates the demo application only when
  BW/Studio is installed and the palette is already installed there (the
  command fails fast with an install hint otherwise). Complex or repeating
  activity input nodes are skipped: the console's `configureActivity` fills
  one leaf value at a time and sibling leaves of the same repeating parent
  overwrite each other. The console command set is version dependent:

  | Console command | BW 6.12 | BW 6.13 |
  |---|---|---|
  | `createTestSuite`, `createTestFile` | available | not available (`Command not found`) |
  | `addInput`, `addAssertion` | fail in some headless workspaces; opt-in | not verified |

  On 6.13 the `.bwt` test commands fail, so `--generate-demo` reports the
  console errors and does not publish the demo application. Mock inputs and
  assertions are opt-in metadata (`test_input`, `test_assertions`) because
  those commands fail in some BW 6.12 headless workspaces; the generated
  `.bwt` is a valid smoke test without them.
- **Dynamic schema selections are design-time only.** The Input/Output Editor
  stores the selected QName in the activity model; the generated runtime does
  not consume it, so activity logic must honour a custom element itself.
- **Platform validation.** Verified on macOS aarch64 with BW6 6.12 / Business
  Studio 4.0 and, for the build/install pipeline, on Windows 11 with BW 6.12
  hotfix 4. Linux runs unit tests in CI. Real BW Studio install E2E validation is environment-dependent
  (on-prem/gated).
- **Headless engine on Windows.** Without a Studio launch configuration the
  engine starts, stays up, loads the palette's model and runtime bundles (the
  activity type is registered with the ActivityManager) and begins deploying
  the application, but the application stays in `Deploying: creating
  bw-application` and never logs `Started BW Application`; `palettekit engine`
  now prints that state when the start times out. Verified on BW 6.12 hf4 /
  Windows 11 against the DemoTools sample. These explanations were tried and
  ruled out, so they are not the cause: the unresolved REST/SOAP binding and
  governance bundles (removing them changes nothing), the missing
  `com.tibco.amf.sca.model.eclipse` bundle (it cannot resolve at runtime),
  Studio's `-Dcom.tibco.pvm.genxdm*` JVM flags, and logging (DEBUG shows no
  suppressed error). The root cause is still open. Use `--studio-launch` (the
  macOS-validated path) or Studio's *Run As > BW Application* on Windows.
- **Engine runs need BW.** End-to-end engine runs require a local BW
  installation, so CI without BW only covers unit-level engine tests and the
  BW6 E2E workflow is gated on a self-hosted runner. `palettekit test` prints
  Maven/Studio instructions when no BW installation is available.
- **Install is not transactional.** p2 profile operations are external and
  stateful. Install has preflight, filesystem rollback and best-effort restore;
  use `palettekit repair` and the [runbook](install-repair-runbook.md).
- **Optional dependencies.** `ruamel.yaml` (comment-preserving designer edits,
  installed with `palettekit[roundtrip]`) and `jsonschema` (descriptor schema
  enforcement) are optional, not required dependencies. Without them the
  designer drops comments and `validate` skips schema checks; the fallback paths
  are only covered by a mocked test (`ruamel.yaml`) or not at all
  (`jsonschema`).
- **No release packaging.** PaletteKit is installed from the checkout; no
  wheel/sdist is published. A locally built wheel now ships the `palettekit`
  package including `palettekit.ui`, its static/vendor assets and the palette
  templates, but it does not ship the SDK examples or docs (resolved at runtime
  only from a checkout).
- **Native TIBCO shared resources** (JMS/JDBC/HTTP/SSL/Identity etc.) are not
  reimplemented; custom SR template packs follow the BW6 SR patterns instead.
- **Designer preview is approximate** - it shows the structural Studio UI, not
  SWT rendering; see [UI.md](UI.md).

## Compatibility contract

- Descriptor `schemaVersion` is validated (`1`).
- Generated artifacts follow the BW6/PDK plugin and shared-resource structure (ecore/genmodel/plugin.xml/MANIFEST.MF/features/p2).
- Changes are guarded by unit/integration/golden tests and the gated BW6 E2E smoke workflow.
