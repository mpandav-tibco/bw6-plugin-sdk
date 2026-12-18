# Support matrix

What PaletteKit supports today, and where validation stops. The target is a
descriptor-driven SDK for building BW6 custom palettes and shared resources as
a simplification of the PDK.

## Platforms

| Platform | What is verified |
|---|---|
| Windows 11 | BW 6.12 HF05: build, install, headless `bwdesign` validation, Studio and a real local AppNode (the seven validation kit apps); the CLI pipeline (`validate`, `plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev` - rebuild/reinstall only); the headless engine against BW 6.13 (see Limitations) |
| macOS aarch64 | Verified with BW 6.12 / Business Studio 4.0 before the one-bundle layout; not re-tested since |
| Linux | Not validated with BW or Business Studio |

BW6 is auto-detected from the TIBCO/BW home. Generated code compiles against
BW 6.12 and 6.13; 6.13 console differences are listed below.

## Supported

| Area | Support |
|---|---|
| BW6 | 6.x, version auto-detected from the TIBCO/BW home; validated on BW 6.12 HF05 on Windows (CLI pipeline, Studio and a real local AppNode); BW 6.13 is the headless engine target (console differences are listed under Limitations) |
| OS | Windows 11 (BW 6.12 HF05: CLI pipeline, Studio and a real local AppNode; BW 6.13 headless engine); Linux is not validated with BW or Studio; macOS was verified before the current layout and not re-tested - see Platforms |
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

- The SWTBot Studio UI sweep (opt-in; see
  [Studio UI testing](studio-ui-testing.md)) exercises every example palette in a
  real TIBCO Business Studio session. It asserts real
  widgets/sections/behavior for the covered cases: property-rules, custom-tab,
  demo-tools, inheritance, multi-sr-demo, graphql-connector, sdk-palette,
  multi-tools, multifile-descriptor, schema-import, dynamic-schema, starter-only,
  async-activity, signalin-activity, the ui-showcase SR/activity editors, and an
  sr-packs fixture palette that renders all 8 SR fragments.
- Verified in Studio: text/password/int/decimal/spinner, checkbox, radio, combo +
  `valueMap`, file/directory/datetime pickers, key/value table, typed table row
  add and cell edit with save/reopen persistence, tooltip/read-only/hidden/
  placeholder, regex validation, `requiredWhen` / `visibleWhen` / `enabledWhen`,
  tab switching, collapsible groups, custom activity tab, custom SR section,
  test-connection button, SR/identity reference pickers, module-property markers,
  filtered activity reference, button handler, dynamic schema editor tabs
  (default tree present), imported XSD/WSDL field rendering, starter/async/
  signal-in activity page structure, property `priority` order, the
  `resourceViewer` link (opens the referenced resource editor), `valuesFrom`
  combo refresh, SR inheritance and multi-SR palettes.
- Remaining limits: conditional rules work per section/tab; they cannot cross
  sections or tabs. `valuesFrom` lists scalars or collections of scalars and
  does not live-refresh while the shared resource's own editor is open.
- Dynamic schema selections are design-time only. The runtime must read
  `activityConfig.getInputElementQName()` / `getOutputElementQName()` itself.

**Demo applications and schemas**

- Demo generation needs BW/Studio and an installed palette. The headless
  console profile lacks `configureActivity`, `createTest*`, `addInput` and
  `addAssertion`, so PaletteKit writes the `.bwp` itself and validates it in a
  second console session; no `.bwt` is created.
- Demo-generator limitations (workspace is still produced/usable for Studio UI):
  SR-picker properties now get a generated backing shared-resource instance and
  process-property binding, but an end-to-end engine deploy of the generated demo
  is not re-verified; dynamic-schema activities can still fail bwdesign validation
  when the sample input has required elements the demo binding cannot fill;
  properties without a default get a type sample (for example a string `"value"`).
- Imported XSD/WSDL supports sequences, nested/global elements, optional and
  repeating elements, scalar types, string enums and local includes/imports.
  Attributes, `xs:choice`, `xs:any`, substitution groups, mixed content,
  recursion, derivation, groups, repeating particles and non-string enums fail
  loading with a named error. Remote schemas are not fetched. Imported fields
  behave like inline fields, but a dedicated engine run is unverified.

**Platforms and the engine**

- Linux is not validated with BW or Studio.
- On BW 6.13, `.bwt` suites need test mode, which stops process starters and
  the runner answers `this.system is null`; use `test --unit` or run the demo
  in Studio. The engine needs a local BW installation and BW's bundled JRE.
- Windows engine validation is BW 6.13 only; macOS is BW 6.12.

**Install, packaging and docs**

- Install is not transactional: p2 profile operations are external and
  stateful. Install has preflight, filesystem rollback and best-effort restore;
  use `palettekit repair` and the [troubleshooting guide](faq.md#repair-a-partial-install).
- Universal Installer files are generated and structure-validated only;
  building and running a real Universal Installer package is unverified. Use
  `palettekit install --package` or the generated `INSTALL.md`.
- PaletteKit is installed from the checkout; no wheel/sdist is published.
  Only `ruamel.yaml` is optional (comment-preserving designer edits);
  `jsonschema` is required.
- Generated help and custom icons have not been checked in a running Studio.
- Native TIBCO shared resources (JMS, JDBC, HTTP, SSL, Identity, ...) are not
  reimplemented. SSL Client references work end to end on 6.13; Identity
  storage works on 6.12, and the Studio picker was exercised for Identity
  Provider and SSL Client (the viewer link opens the referenced resource
  editor), but binding them into a running application is unverified.

## Compatibility contract

- Descriptor `schemaVersion` is validated (`1`).
- Generated artifacts follow the BW6/PDK plugin and shared-resource structure
  (ecore/genmodel/plugin.xml/MANIFEST.MF/features/p2).

For the complete validation evidence, see the engineering docs in the
repository (`SDK-VALIDATION.md`, `INSTALL-VALIDATION.md`) and
[troubleshooting](faq.md).
