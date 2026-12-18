# Platforms and limits

What PaletteKit supports today, and where validation stops.

## Platforms

| Platform | What is verified |
|---|---|
| macOS (aarch64) | BW 6.12 / Business Studio 4.0 end to end: build, install, Studio and the headless engine |
| Windows 11 | CLI pipeline against BW 6.12 hotfix 4 (`validate`, `plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev`); headless engine against BW 6.13 |
| Linux | Not validated with BW or Business Studio |

BW6 is auto-detected from the TIBCO/BW home. Generated code compiles against
BW 6.12 and 6.13; 6.13 console differences are listed below.

## Supported

| Area | Support |
|---|---|
| Activity kinds | `sync`, `async`, `starter` (event source), `signalin` (Signal-In; aliases `signal-in`, `signal_in`) |
| Schema modes | `inline` and `dynamic` (Input/Output Editor tabs) |
| Imported schemas | `inputSchema`/`outputSchema`/`faultSchema` from a local XSD element or WSDL message/element, converted to the inline field model at load time; see Limitations for supported constructs |
| Activities per palette | multiple; one design, one model and one runtime bundle per palette, with a design feature and a model feature |
| Shared resources | multiple per palette; model/design/runtime bundles and design/model features generated; activities can bind them by name, and fields can reference native BW resources |
| Shared-resource field types | string, password, int, long, short, boolean, float, double, decimal, object, array, file |
| Shared-resource features | labels, sections, groups, defaults, required/optional, module properties, enums, controls, hidden/read-only, placeholders, priority, columns, value maps, resource references, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation, custom sections, design-time test connection |
| Activity properties | General tab always; Advanced tab when declared. Text, password, combo, checkbox, radio, spinner, file picker, directory picker, datetime, table, activity reference and button controls; custom tabs with a user-owned section class |
| Descriptors | single-file and multi-file (`ref`), `schemaVersion: 1`, inheritance with `abstract: true` and `extends` |
| Icons | optional PNG `icon` on the palette, activities and shared resources; derived 16/32/48 variants |
| Commands | `init`, `validate`, `plan`, `generate`, `docs`, `build`, `install` (including `--package`), `package`, `uninstall`, `repair`, `dev`, `engine`, `test`, `ui`, `doctor`, `clean`, `schema`, `reference` |
| Generated documentation | self-contained HTML user guide from the descriptor; Eclipse help bundle with TOC, contexts and `BWContextHelp` registration |
| Headless engine | sync/starter/async activities, shared resources, `.bwt` suites, OSGi console, clean exit, JUnit 5 extension |
| Demo app generation | `palettekit test --generate-demo` creates the BW application and process `.bwp`, writes sample values and optionally exports an EAR |
| Unit tests (engine-free) | `palettekit test --unit` creates user-owned `logic/test/<Activity>LogicTest.java` stubs and runs them with BW's JUnit 5 jars, no engine or Maven |
| Distribution packaging | deterministic `<Name>-<version>.zip` with palette payload, `INSTALL.md`, silent-install properties, BOM, `release_build.xml`, `MANIFEST.json` and `SHA256SUMS`; `install --package` verifies integrity and zip-slip safety |

## Key limitations

**Studio and property UI**

- A SWTBot sweep in `tools/qa-studio-ui-macos/` exercises every example palette in
  a real TIBCO Business Studio 6.12 session; the per-item evidence matrix lives
  in that folder's `COVERAGE.md`.
- Verified in Studio: property controls (text, password, int, decimal, spinner,
  checkbox, radio, combo + `valueMap`, file/directory/datetime pickers, key/value
  table, typed table rows with save/reopen persistence); field states and rules
  (tooltip, read-only, hidden, placeholder, regex validation,
  `requiredWhen`/`visibleWhen`/`enabledWhen`, priority order); tabs and sections
  (tab switching, collapsible groups, custom activity tab, custom SR section,
  test-connection button and handler); references and pickers (SR/identity
  reference with viewer link, module-property markers, filtered activity
  reference, `valuesFrom` combo refresh, dynamic schema editor tabs, imported
  XSD/WSDL field rendering, starter/async/signal-in activity pages, SR
  inheritance and multi-SR palettes).
- **Conditional rules work per section or tab** - they cannot cross sections or
  tabs.
- **`valuesFrom` lists scalars** or collections of scalars, and does not
  live-refresh while the shared resource's own editor is open.
- **Dynamic schema selections are design-time only**; the runtime must read
  `activityConfig.getInputElementQName()` / `getOutputElementQName()` itself.

**Demo applications and schemas**

- Demo generation needs BW/Studio and an installed palette. The headless console
  profile lacks `configureActivity` and `createTest*`, so PaletteKit writes the
  `.bwp` itself and validates it in a second console session; no `.bwt` is
  created.
- Demo-generator limits: SR-picker properties get a generated backing
  shared-resource instance, but an end-to-end engine deploy of the generated demo
  is not re-verified; dynamic-schema activities can still fail bwdesign
  validation when the sample input has required elements the demo binding cannot
  fill; properties without a default get a type sample.
- Imported XSD/WSDL supports sequences, nested/global elements, optional and
  repeating elements, scalar types, string enums and local includes/imports.
  Attributes, `xs:choice`, `xs:any`, substitution groups, mixed content,
  recursion, derivation, groups, repeating particles and non-string enums fail
  loading with a named error. Remote schemas are not fetched. Imported fields
  behave like inline fields, but a dedicated engine run is unverified.

**Platforms and the engine**

- Linux is not validated with BW or Studio.
- On BW 6.13, **`.bwt` suites need test mode, which stops process starters** and
  the runner answers `this.system is null`; use `test --unit` or run the demo in
  Studio. The engine needs a local BW installation and BW's bundled JRE.
- Windows engine validation is BW 6.13 only; macOS is BW 6.12.

**Install, packaging and docs**

- **Install is not transactional**: p2 profile operations are external and
  stateful. Install has preflight, filesystem rollback and best-effort restore;
  use `palettekit repair` and the [troubleshooting guide](faq.md#repair-a-partial-install).
- Universal Installer files are generated and structure-validated only; building
  and running a real Universal Installer package is unverified. Use
  `palettekit install --package` or the generated `INSTALL.md`.
- PaletteKit is installed from the checkout; no wheel/sdist is published. Only
  `ruamel.yaml` is optional (comment-preserving designer edits); `jsonschema` is
  required.
- Generated help and custom icons have not been checked in a running Studio.
- Native TIBCO shared resources (JMS, JDBC, HTTP, SSL, Identity, ...) are not
  reimplemented. SSL Client references work end to end on 6.13; Identity storage
  works on 6.12; binding them into a running application is unverified.