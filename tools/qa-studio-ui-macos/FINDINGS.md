# Studio UI validation - findings log

Facts discovered while exercising every example in real Studio that are not
already encoded in the tests: verified behavior lives in `COVERAGE.md` and the
SWTBot tests under `src/`.

## Environment

- Stale hand-built `examples/sharedresource-apiconnection` bundles collided with
  the inheritance example's `apiconnectionResource` extension parser
  (`JndiResourceFactoryImpl` ClassNotFound). Disabled; jars in
  `$BW_HOME/.stale-apiconnection-backup/`. Do not re-enable them.
- Two palettes that each register a shared resource named "API Connection" both
  exist (inheritance + sdk-palette). The New wizard must target the right
  extension ID (`...apiconnection.design.wizard`).

## Demo generator limitations (not UI bugs)

1. Shared-resource picker properties are filled with the string sample
   `"value"` and no backing shared-resource instance is created, so a later
   engine deployment of the demo app fails with `TIBCO-BW-CORE-500606` (seen in
   multi-sr-demo, graphql-connector, sdk-palette). The generated workspace is
   still valid for Studio UI tests.
2. Dynamic-schema activities (`LookupCustomer`, `InvokeAsync` in sdk-palette)
   fail bwdesign validation with `TIBCO-BW-DT-VALIDATION-500006` because the
   sample input XSD has required elements but the demo input binding is empty.
3. Properties without a default get the type sample (`"value"` for strings) in
   the generated demo process (e.g. `traceFile`).

## Palette name collisions in one Studio install

With every example palette installed at once, several shared resources share a
display name and the New Resource wizard / editor lookup can open the wrong
type:

- `HTTP Connection`: multifile-descriptor vs the sr-packs fixture
  (`SrPacksAll`). MultiFileDescriptorUiTest fails with "Connection section
  header missing" when the fixture is installed (its fragment declares no
  sections).
- `API Connection`: inheritance vs sdk-palette. InheritanceUiTest sees sdk
  palette's `Base Url` value in its Host field.

Workaround used for the docs captures: uninstall the conflicting palette,
run the test, reinstall it. A durable fix is to target the wizard entry and
editor by extension id / resource type in the tests.

## Screenshot capture notes

`AbstractUiTest.saveScreenshot` prints a widget (or a content child when a
shell was never laid out) to PNG when `UITEST_CAPTURE=true`; `saveScreen` uses
`screencapture`. Some shared-resource editor shells are never laid out in the
headless run (all candidate composites have zero size), so no image can be
captured for them - those cases are left without a docs image rather than
shipping a blank one.
