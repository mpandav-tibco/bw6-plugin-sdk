# PaletteKit support matrix

What PaletteKit supports today, and where validation stops. The target is a descriptor-driven SDK for building BW6 custom palettes/plugins as a simplification of the PDK.

## Platforms

| Platform | What is verified |
|---|---|
| Windows 11 | BW 6.12 HF05: build, install, headless `bwdesign` validation, Studio and a real local AppNode (the seven validation kit apps); the CLI pipeline (`validate`, `plan`, `generate`, `build`, `install`, `repair`, `uninstall`, `dev` - rebuild/reinstall only); the headless engine against BW 6.13 (see Limitations) |
| macOS aarch64 | Verified with BW 6.12 / Business Studio 4.0 before the one-bundle layout; not re-tested since |
| Linux | Not validated with BW or Business Studio |

## Supported

| Area | Support |
|---|---|
| BW6 | 6.x, version auto-detected from the TIBCO/BW home; validated on BW 6.12 HF05 on Windows (CLI pipeline, Studio and a real local AppNode); BW 6.13 is the headless engine target (console differences are listed under Limitations) |
| OS | Windows 11 (BW 6.12 HF05: CLI pipeline, Studio and a real local AppNode; BW 6.13 headless engine); Linux is not validated with BW or Studio; macOS was verified before the current layout and not re-tested - see Platforms |
| Activity kinds | `sync`, `async`, `starter` (event source), `signalin` (Signal-In event source; aliases `signal-in`, `signal_in`) |
| Schema modes | `inline` and `dynamic` (Input/Output Editor tabs) |
| Imported schemas | `inputSchema`/`outputSchema`/`faultSchema` import the activity fields from a local XSD file (one global element) or from the inline `types` schemas of a WSDL file (by `message` or by `element`), converted into the inline field model at descriptor load time; see Limitations for the supported constructs |
| Activities per palette | multiple; one design, one model and one runtime bundle per palette, with a design feature and a model feature |
| Shared resources | multiple per palette; model/design/runtime bundles and design/model features generated; activities can bind them by name, and fields can reference native BW resources |
| Shared-resource field types | string, password, int, long, short, boolean, float, double, decimal, object, array, file |
| Shared-resource features | default, label, tooltip, required/optional, moduleProperty, enum, section, control, hidden, placeholder, readOnly, priority, columns, group, valueMap, resource reference, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation, user-owned custom sections (`customSections`, see Limitations), design-time test connection (`testConnection`, see Limitations) |
| Activity properties | General tab (always) and Advanced tab (generated only when the activity declares `tab: advanced` properties); text, password, combo, checkbox, radio, spinner, file picker, directory picker, datetime, table (typed rows), activity reference, button (click calls a user-owned handler under `logic/design/`); extra custom tabs (`customTabs`) with a hand-written, user-owned section class under `logic/design/` (see Limitations) |
| Descriptors | single-file and multi-file (`ref`) composition, `schemaVersion: 1` |
| Descriptor inheritance | `abstract: true` templates and single-parent `extends` for activities and shared resources (same-file or via `ref:`); resolved at load time before validation, abstract entries validated but never generated; `validate` reports inherited counts - see Limitations |
| Icons | optional PNG `icon` on the palette, on activities and on shared resources (path relative to `palette.yaml`, at most 1 MiB); the 16/32 palette, 16/32/48 activity and 16/48 shared-resource variants are derived from the one file - see Limitations for SVG and scaling |
| Commands | `init`, `validate`, `plan`, `generate`, `docs`, `build`, `install` (including `install --package <zip>`), `package`, `uninstall`, `repair`, `dev` (watch/rebuild only), `engine`, `test`, `ui`, `doctor`, `clean`, `schema`, `reference` |
| Generated documentation | `palettekit docs -d palette.yaml [-o OUT]` renders a self-contained HTML user guide (no network, one shared stylesheet) from the descriptor; `build` also writes it to `dist/palette/<version>/doc/` unless `--no-docs` is given. Palette `documentation` (overview/links) and activity `documentation` feed the pages; all descriptor text is HTML-escaped |
| Studio help bundle | `generate`/`build` emit a `<package>.palette.<name>.help` bundle (member of the design feature, jarred into `design/plugins/`): Eclipse help TOC + contexts (one topic/context per activity and shared resource, over the same docgen pages, relative links only) and a `com.tibco.bw.design.BWContextHelp` registration keyed by the palette drawer's `productID`, whose base URL is the installed palette's `doc/index.html` (substituted at build time from `--bw-home`); the build's `doc/index.html` maps BW's `#cshid=` fragment to the activity page — see Limitations for Studio rendering |
| Headless engine | sync/starter/async activities, shared resources, `.bwt` suites, OSGi console, clean exit, JUnit 5 extension |
| Demo app generation | `palettekit test --generate-demo` drives `bwdesign` to create the BW module/application and process `.bwp`, writes sample properties/inputs into the `.bwp`, validates the app and optionally exports an EAR (the palette must be installed in Studio; no `.bwt` is created) |
| Unit tests (engine-free) | `palettekit test --unit` creates user-owned `logic/test/<Activity>LogicTest.java` stubs once, builds the workspace, compiles them with the JUnit 5 jars shipped with BW and runs them via the JUnit Platform Launcher (no engine, no Maven); covers typed `execute(input)` (sync), `start(input, job)` over a Proxy controller (async) and the output bean + `writeFields` (starter/signalin) - see Limitations for what needs the engine |
| Distribution packaging | `palettekit package` produces one deterministic `<Name>-<version>.zip` (palette payload, manual `INSTALL.md`, silent-install properties, BOM descriptors, Ant `release_build.xml`, `MANIFEST.json`/`SHA256SUMS`); `palettekit install --package` verifies integrity (tamper and zip-slip safe) and reuses the normal install flow. The Universal Installer files are generated and structure-validated only (see Limitations) |

## Limitations

These are the current limits; anything not listed as supported above is not supported.

### Activities and property UI

- **Activity logic.** `sync` and `async` activities have typed input/output and
  a user-owned class under `logic/` ([guide](ACTIVITY-LOGIC.md)); their generated
  bases expose the current job's BW `ProcessContext` as `processContext()` (a
  `ThreadLocal` set around the typed call/`postExecute`/`onCancel` and cleared in
  a `finally` block, so it is `null` outside an execution and does not propagate
  to other threads, e.g. after `job.setPending(...)`); `starter`
  and `signalin` (Signal-In) activities get the same typed output bean as the
  event payload (`emit(...)`), with the BW lifecycle owned by the generated
  base, and no `processContext()` (no process instance exists in their
  lifecycle; the inherited `eventSourceContext` is available instead); a
  Signal-In differs only in its design registration (`type="Signalin"`
  without the starter-only `isEventSource`/`canCreateInstance` attributes, and
  ecore `activitytype` `Signal-In`). Its generated demo runs on the BW 6.13
  headless engine: the process-level Conversation correlation set, the `Key`
  property definition and the property alias that PaletteKit writes into the
  demo `.bwp` let the plain `emit(output)` event reach the waiting Signal-In
  and the process complete without faulting. The same flow in the Studio GUI
  is not verified. An existing user-owned
  raw-API async/starter class keeps compiling beside the generated base (the
  base is additive).

- **Studio run coverage.** Sync activities and shared resources are verified
  in Studio on Windows (BW 6.12 HF05) with the one-design/one-model/one-runtime
  layout: the validation kit apps 01 UI showcase, 03 schema import and 04
  inheritance run correctly in Studio after the layout change. Kit apps 02
  custom tab, 05a starter-only, 05b Signal-In and 06 alias check are built,
  headless-validated and run on a real local AppNode, but their Studio runs
  are left for the user to confirm. Other multi-activity starter/async palettes
  remain covered by the headless engine.
- **Unit tests without the engine are logic-only.** `palettekit test --unit`
  calls the typed logic entry point directly and builds `activityConfig`
  through the EMF Factory, but it cannot exercise XML decoding/encoding
  through a `ProcessContext` (`execute(N, ...)`/`postExecute`) - for
  `sync`/`async` logic `processContext()` is therefore `null` in these
  tests (the generated stubs assert that) - `emit`/
  `newEvent` for starter/signalin activities, BW's shared-resource injection
  (the resource field stays `null` unless the test sets a mock), or process
  starters. Starter `writeFields` is exercised against a real TxDM-bridge
  `FragmentBuilder` when that bridge is on the BW classpath (BW 6.13 verified)
  and falls back to a recording `FragmentBuilder` proxy otherwise. Activities
  with a custom `runtimeTemplate` get no generated test, and a pre-existing
  raw-API activity class gets a bean/raw-entry-point test instead of the
  typed one.
- **Custom property tabs are hand-written.** `customTabs` registers extra tabs whose
  section class `logic/design/<Activity><Tab>Section.java` PaletteKit creates once
  as a compiling skeleton and never overwrites; properties declared with
  `tab: <custom tab>` are model attributes only (no generated control, no
  conditional rules) and the hand-written section binds them. The `plugin.xml`
  registration follows the PDK shape; rendering of a custom tab in Studio
  is not verified.
- **Custom shared-resource sections are hand-written.** `customSections`
  registers extra sections on the generated SR form page: the section class
  `logic/design/<Resource><Section>Section.java` PaletteKit creates once as a
  compiling skeleton (extending BW's `AbstractBWSharedResourceSection`) and
  never overwrites, copied into the SR design bundle and instantiated by the
  generated `<Resource>Page` after the generated sections (shared-resource
  sections are not registered through `plugin.xml`). Fields declared with
  `section: <custom section>` are model attributes only (no generated
  control, no conditional rules) and the hand-written section binds them. A
  resource declaring `customSections` no longer gets the non-compiled
  `templates/SRSectionTemplate.java.txt` starter (resources without custom
  sections keep that template unchanged). The custom section renders in Studio
  on Windows (BW 6.12, kit `01-ui-showcase`).
- **Shared-resource test connection is hand-written logic in a generated
  section.** `testConnection: true` (or `{label: ...}`) on a shared resource
  with at least one field generates a `<Resource>TestConnectionSection` on
  the SR form page (registered last, after the generated and custom
  sections): a button plus a read-only result label. Clicking it runs your
  user-owned `logic/design/<Resource>ConnectionTester.java` - created once
  and never overwritten, its `package`/model import kept in sync on copy -
  as `test(<Resource> config)` (the typed EMF model object, read through its
  generated getters) on a background thread, with the button disabled while
  it runs; the outcome (`TestResult`: `ok` + `message`, a generated class in
  the design bundle) is shown as OK/Failed on the UI thread and anything
  thrown becomes a failure message. The tester compiles into the design
  bundle only and must not depend on the runtime bundle, so logic it needs
  has to live in the design bundle. The stub returns a failed
  "not implemented" result until implemented. The button, result label and
  click flow are verified in Studio on Windows (BW 6.12, kit
  `01-ui-showcase`).
- **Activity property UI.** The General tab is always generated; the Advanced
  tab (section class and `plugin.xml` registration) is generated only when an
  activity declares at least one `tab: advanced` property, so activities
  without advanced properties do not show an empty Advanced tab in Studio.
  General/Advanced tabs generate text, password, combo,
  checkbox, radio, spinner, file-picker, directory-picker, datetime, table,
  activity-reference and button controls. The datetime, table and activity-reference
  controls cannot be module properties (`moduleProperty: true` is rejected at
  load time) because BW's calendar/time field has no databinding value
  property and the table/activity-reference fields are bound manually; a
  datetime value is an ISO-8601 string synced manually (empty means unset,
  but the widget always shows a concrete date/time). Table rows are stored
  as a typed EMF containment list (a generated `<Activity><Property>Entry`
  row class) and read at runtime through the typed model getters. A button
  is not a model property at all (no EMF feature, type, default or binding;
  only `name`/`label`/`tooltip`/`tab`/`visibleWhen`/`enabledWhen` are
  accepted): clicking it calls your user-owned
  `logic/design/<Activity><Property>ButtonHandler.java`, created once and
  never overwritten, as `onClick(Shell, <Activity> model)` from inside a
  recording command on the section's editing domain, so handler edits to
  the model are transactional. Spinner and check-box value conversion, the
  Advanced tab (showing only properties declared `tab: advanced`),
  the shared-resource editor with its module-property picker and Test
  Connection button, and the activity button widget are verified in Studio on
  Windows (BW 6.12; kits `01-ui-showcase`, `04-inheritance`).
  File, directory, datetime, table and activity-reference widgets are
  generated, but their rendering in Studio is unverified, as is the runtime
  persistence round-trip of table rows. Shared-resource fields additionally
  generate key/value table controls. `visibleWhen`/`enabledWhen`/
  `requiredWhen` rules are generated for shared-resource fields and for
  activity properties (picker/datetime/table/activity-reference properties
  and buttons can be targets but not controllers; `requiredWhen` is rejected
  on a button), but rules cannot cross sections (or
  tabs, for activity properties).

### Demo applications and schemas

- **Demo app generation.** `bwdesign` creates the demo application only when
  BW/Studio is installed and the palette is already installed there (the
  command fails fast with an install hint otherwise). The headless console
  profile has no `configureActivity`, `createTestFolder`, `createTestSuite`,
  `createTestFile`, `addInput` or `addAssertion` commands (BW 6.13 answers
  `Command not found`; the same profile on Windows BW 6.12 lacks them too),
  so PaletteKit creates the module/process with the console, writes sample
  property values and simple input mappings into the generated `.bwp`
  itself, and validates in a second console session. No `.bwt` test file is
  created. Complex or repeating activity input nodes and table properties
  are skipped: a table holds typed rows, not a scalar sample value, and no
  validator requires a row. A `signalin` activity is not a process starter:
  the demo process starts with a Timer, is configured for Single AppNode
  activation (`scalable="false"`) and the Signal-In gets a Conversation
  correlation together with the wiring the BW compiler and engine require
  for it — a process-level `correlationSets` declaration of the Conversation
  set (property `Key`), a WSDL definition in `tibex:Types` registering that
  property, and a `propertyAlias` extracting the constant key `"true"` from
  the Signal-In output element. The correlation element alone is not
  runnable: without the set the BW 6.13 engine faults at the Signal-In with
  `Parameter 'uri' cannot be null`, and without the alias an emitted event
  never matches the waiting instance. Activities declared without fault fields get an empty inline
  `<Activity>Fault` element in the demo `.bwp`, because the runtime cannot
  resolve the fault reference bwdesign emits otherwise.
- **Imported XSD/WSDL schemas.** `inputSchema`/`outputSchema`/`faultSchema`
  (`{file, element}` for an XSD or a WSDL's inline types, `{file, message}`
  for a WSDL message with a single element-typed part) convert the selected
  root element's complex type into the inline field model at load time, so
  the generated XSD and typed beans are the same as for inline fields.
  Supported: `sequence`/`all` (nested sequences flatten), named and
  anonymous complex types, global element `ref`s, `minOccurs="0"` ->
  `optional`, `maxOccurs` > 1/`unbounded` -> `array`, the built-in scalar
  types (the wider integer/string families collapse onto the closest
  descriptor scalar; `base64Binary` becomes `string`), `simpleType`
  restrictions -> base type with enumerations -> `enum` (string bases
  only; other facets are ignored), and local `xs:include`/`xs:import`.
  A directly repeating element becomes a container field whose items carry
  the same name (the generated XSD nests it once); a source wrapper element
  maps to an `object` holding an `array`. Everything else fails loading with
  an error naming the file, element and construct: attributes on complex
  types, `xs:choice`, `xs:any`/`xs:anyAttribute`, substitution groups,
  mixed content, recursive types, `complexContent`/`simpleContent`
  derivation, `xs:group` references, repeating particles, abstract
  elements, non-string enumerations, unknown types, and a non-complex root
  element. Remote schema locations are not fetched. Imported fields behave
  like inline fields at runtime, but a dedicated headless-engine run of an
  imported-schema palette is not verified.
- **Dynamic schema selections are design-time only.** The Input/Output Editor
  stores the selected QName in the activity model; the generated runtime does
  not consume it automatically, so activity logic must honour a custom element
  itself. The QName is available through
  `activityConfig.getInputElementQName()` / `getOutputElementQName()` (listed
  in the generated stub for `schema: dynamic` activities; see
  [Dynamic schema activities](ACTIVITY-LOGIC.md#dynamic-schema-activities)).

### Platforms and the engine

- **Platform validation.** Verified on Windows 11 with BW 6.12 HF05 (CLI
  pipeline, Studio and a real local AppNode) and with BW 6.13 as the headless
  engine target. macOS was verified before the current layout and has not been re-tested; Linux is not validated with BW or Studio.
- **BW 6.13.** Descriptor-driven palettes, including shared resources, build and
  compile against BW 6.13 as well as 6.12 (Windows 11). Generated
  shared-resource code avoids `SharedResourceContext.getDependencyHandler()`,
  which 6.13 removed. A shared resource runs in the 6.13 engine: the GraphQL
  connector example was exercised end to end (HTTP and HTTPS, every auth mode,
  retries, typed faults, polling and WebSocket subscriptions).
- **Headless engine on Windows.** On BW 6.13 / Windows 11, `palettekit engine`
  starts a stock application and applications that use a PaletteKit palette,
  and timer-started processes run the palette's activities.
  `palettekit engine` prints the application state when a start times out.
- **`.bwt` suites on BW 6.13.** The `/bwut` service needs test mode, which also
  stops process starters from firing (`--test-mode`, implied by `--suite-xml`).
  With test mode on, the BW 6.13 runner answers `this.system is null` and no
  suite runs. Workaround: use `palettekit test --unit` for logic tests, or run
  the demo application in Studio.
- **Engine runs need BW.** End-to-end engine runs require a local BW
  installation. Without one, `palettekit test` prints Maven/Studio instructions
  instead of running.

### Install, packaging and dependencies

- **Install is not transactional.** p2 profile operations are external and
  stateful. Install has preflight, filesystem rollback and best-effort restore;
  use `palettekit repair` and the [runbook](install-repair-runbook.md).
- **Optional dependency.** Only `ruamel.yaml` is optional: it provides
  comment-preserving designer edits, is installed with the `roundtrip` extra,
  and without it the designer falls back to PyYAML and drops comments.
  `jsonschema` (descriptor schema enforcement) is a required dependency and
  ships with the install.
- **No release packaging.** PaletteKit is installed from the checkout; no
  wheel/sdist is published. A locally built wheel ships the `palettekit`
  package including `palettekit.ui`, its static/vendor assets and the palette
  templates, but it does not ship the SDK examples or docs (resolved at runtime
  only from a checkout). (Palette distribution zips from `palettekit package`
  are a separate, per-palette artefact.)
- **Universal Installer files are templates, not a verified installer build.**
  The `install/silent-*.properties`, `install/bom/` descriptors and
  `install/release_build.xml` in a package zip follow the structure of the
  PDK packaging templates and are validated as structure only (XML parses,
  required keys/tokens present, deterministic output). Building and running a
  real Universal Installer package from them is not verified; the supported
  handover path is `palettekit install --package` or the manual steps in the
  generated `INSTALL.md`.

### Shared resources, designer and documentation

- **Referencing BW shared resources.** A shared-resource field with
  `resourceType` now reaches the runtime: the generated resource declares a BW
  dependency on the picked resource and exposes it as
  `get<Field>Reference()` (a `ResourceReference`; `getResource()` is BW's own
  object). This works end to end on 6.13 for **SSL Client** (through a Keystore
  Provider): the GraphQL example takes its `SSLContext` from it. **Identity** is
  wired the same way in the GraphQL example and its storage works on BW 6.12:
  an identity reference lands in the configuration map as
  `.identityReferences = [[SubjectConfiguration QName, resource name]]`, and
  `SubjectResource.getUserPassword()` decrypts Studio's `#!`-obfuscated values.
  Not verified for Identity: BW binding the `SubjectResource` into a running
  application, the Studio picker, and whether the field should offer
  `sipResource` (this example) or `userIdResource` (what BW's own HTTP Proxy
  editor uses; both hold a `SubjectConfiguration`). The other BW types (OAuth
  Configuration, HTTP Proxy, HTTP Client, Thread Pool) use the same mechanism
  but have not been exercised, and the connector must read each type's own
  object (BW-internal API, not a stable contract). References are mandatory by
  default (`MANDATORY_SINGULAR`: BW keeps the resource unresolved until one is
  picked); `optional: true` generates an `OPTIONAL_SINGULAR` dependency
  instead. `resourceType` requires an explicit `resourceFileExtension`, and
  malformed QNames/extensions or conditional rules that cross sections fail
  descriptor validation.
- **Property defaults are EMF defaults.** Activity property defaults are emitted
  as `defaultValueLiteral` on the generated Ecore attributes, so the typed
  getters (`activityConfig.getX()`) return the default for a never-set property.
- **Native TIBCO shared resources** (JMS/JDBC/HTTP/SSL/Identity etc.) are not
  reimplemented.
- **Designer preview is approximate** - it shows the structural Studio UI, not
  SWT rendering; see [UI.md](UI.md).
- **Custom icons.** `icon` accepts only PNG files (SVG is rejected at load
  time; there is no SVG renderer without a new dependency). Variants are
  scaled with Pillow when it is installed, otherwise with a built-in scaler
  for 8-bit non-interlaced PNGs; an interlaced or 16-bit icon without Pillow
  fails generation with a message to install Pillow or supply an already
  correctly sized PNG. Derived variants keep the aspect ratio on a
  transparent square and the referenced bundle slots are the existing
  palette/activity/shared-resource ones, but rendering of custom icons in
  Studio is not verified.
- **Descriptor inheritance limits.** `extends` takes a single parent of the
  same kind (activity extending a shared resource, or vice versa, is
  rejected, as are cycles and unknown parents). A child's `kind` may not
  contradict its parent's effective kind (an omitted kind inherits; an
  omitted parent kind counts as the `sync` default). Abstract entries are
  validated but generate nothing: an unused abstract entry is allowed, a
  descriptor with only abstract activities is an error, and a concrete
  activity cannot bind directly to an abstract shared resource (extend it
  with a concrete resource instead). The designer UI preserves
  `abstract`/`extends` on save without flattening inherited entries.
- **Generated user guide is descriptor-only.** `palettekit docs` renders text
  and tables from the descriptor (activities, properties, schemas, shared
  resources, plus the generated message code and logger name); it contains
  no screenshots and cannot document custom logic under `logic/`, whose
  faults and log calls are palette-specific.
- **Studio help rendering is unverified.** The generated help bundle and
  the BW `BWContextHelp` registration (product id + `#cshid=` redirect in
  the build's `doc/index.html`) have not been checked in a running Studio:
  whether Business Studio's Eclipse Help shows the TOC, whether F1
  context help reaches the per-activity contexts, and whether the BW Help
  view follows the redirect to the activity page all need a manual check.
  The registration also assumes the palette is installed at the standard
  `<BW_HOME>/bw/palettes/<name>/<version>/` location that `palettekit
  install` uses; a palette copied elsewhere keeps a stale help URL
  (users can override it with BW's customized help URL preference).

## Compatibility contract

- Descriptor `schemaVersion` is validated (`1`).
- Generated artifacts follow the BW6/PDK plugin and shared-resource structure (ecore/genmodel/plugin.xml/MANIFEST.MF/features/p2).
