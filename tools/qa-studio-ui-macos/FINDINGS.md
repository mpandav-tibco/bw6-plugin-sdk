# Studio UI validation — findings log

Facts discovered while exercising every example in real Studio. Source of truth
for the docs update after the sweep completes.

## Environment

- Stale hand-built `examples/sharedresource-apiconnection` bundles collided with
  the inheritance example's `apiconnectionResource` extension parser
  (`JndiResourceFactoryImpl` ClassNotFound). Disabled; jars in
  `$BW_HOME/.stale-apiconnection-backup/`. After disabling, `InheritanceUiTest`
  passes with no workaround.
- Two palettes that each register a shared resource named "API Connection" both
  exist (inheritance + sdk-palette). The New wizard must target the right
  extension ID (`...apiconnection.design.wizard`).

## Generator behaviour confirmed

- Shared-resource editor: enum + `valueMap`, regex validation (`Pattern.find`),
  read-only/hidden/placeholder, `visibleWhen`/`enabledWhen`/`requiredWhen`,
  keyvalue table, TLS toggle, collapsible groups, custom sections, Test
  Connection - all render as declared (ui-showcase).
- `priority` orders fields top-to-bottom within a section (higher first), and
  newly visible fields keep their slot: ui-showcase Connection labels render
  Scheme y=347, Endpoint 379, Port 414, Region 449, Mode 481, Default Headers
  542, Notes 602, Retries 637, Certificate File 672 for priorities 100..10; in
  TOKEN mode Mode 481, Token 513, Manual Hint 545, Default Headers 606
  (60/50/45/40). Asserted by ShowcaseClientUiTest.
- Activity editor: property tabs, typed table with add row, filtered activity
  reference, checkbox, radio, button handler dialog - confirmed (ui-showcase);
  typed table cell editing (string/int via text cell editor, boolean via
  checkbox cell editor) and persistence across save + close/reopen of the
  process editor confirmed by RunShowcaseUiTest;
  custom tab from hand-written section confirmed (custom-tab); conditional rules
  confirmed (property-rules); inheritance overrides and module-property marker
  confirmed (inheritance); visibleWhen on SR fields confirmed (multi-sr-demo).
- `requiredWhen` marker on a password field uses the row-label fallback (no
  `getFieldLabel()` on password fields).
- SR field labels that differ from the field name only by case were being
  discarded and humanized (`STARTTLS` -> "Start Tls"). Fixed in
  `sharedresource/common.py` `_label`: the declared label now wins; the
  humanized name is only used when no label is given (or it repeats the name
  verbatim). Found by the sr-packs sweep (SMTP fragment).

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
4. Fixed during this sweep: complex/array input fields were skipped, and typed
   leaves lacked `xs:int`/`xs:decimal`/`xs:boolean` constructors; demo-tools
   demo generation now succeeds.

## valuesFrom combo refresh (graphql-connector, verified)

The Operation Name combo repopulates from the selected GraphQL Client's
`Operations` field in real Studio: before selection `[value]`, after assigning
the client process property `[opAlpha, opBeta]` with `opAlpha` selected.

Root cause: the generated populate code resolved the shared resource by the
*shared-resource name* (`BWResourceUtil.getSharedResourceEObject(getInput(),
"GraphQLClient")`), but a `PropertyField` stores the *process-property (BPEL
variable) name* in the activity attribute (`GraphqlClientProperty`). No variable
matched, so the lookup returned null and the combo kept only the model value.
Fixed in `palettekit/generator_sections.py`: the lookup first uses the
activity's resource-reference value (the declared resource name remains only as
a fallback), and the model adapter now dispatches `refreshValues()` to the SWT
UI thread when EMF notifies from a background thread.

## Resource viewer link (ui-showcase, verified)

`ResourceViewerUiTest` creates an Identity Provider (`userIdResource`, a
`SubjectConfiguration`) and an SSL Client (`sslClientResource`), selects each
through the viewer's Browse button in the ShowcaseClient SR editor, then
activates the viewer's ImageHyperlink. Both the default
`resourceViewer: resource` (SSL Client) and `resourceViewer: identity`
(Identity Provider) hyperlinks opened the referenced resource's editor
(`IdentityViewerTarget.userIdResource`, `SslViewerTarget.sslClientResource`).

- The viewer renders as an `ImageHyperlink` carrying the field label; its
  activation resolves the name through the `sr.index` and calls
  `IDE.openEditor` (`SRHyperLinkOpener`). The Browse button next to it opens
  `BWSharedResourcePicker` ("Select <Type> Resource Template").
- A resource created in the running session is not in `sr.index` until it is
  indexed: the picker listed nothing (and the hyperlink could not resolve the
  name) without an explicit `IndexerService.index(WorkingCopy)` call. The test
  does that through reflection after closing the resource editor.
- The picker's table has one row per match but empty cell text (the details
  CLabel shows the resource path); the test asserts the details text and
  confirms with OK.

## Starter property page (starter-only, verified)

`WatchEvents` tab list: General, Description, Advanced, OTel Attributes, Output,
Fault - no Input tab (modeled as `tibex:receiveEvent createInstance="yes"` with
an eventSource config and no input binding). General: Name, Event Name (`orders`).
Advanced: core Sequence Key / Custom Job Id then Correlation Key (tooltip).
Output tree shows `<Activity>Output` fields; Fault tree marks optional fields
with `?`. The demo process contains only the starter (no Timer inserted).

## Async activity property page (async-activity, verified)

`SubmitJob` tabs: General, Description, Advanced, OTel Attributes, Input, Output,
Fault. General: Poll Interval (ms) spinner = 1000. Advanced: Timeout (s) spinner
= 60. Input: mapping tree `$ModuleProperties`, `$_processContext`, `$Timer`,
`SubmitJob-input` -> `SubmitJobInput` -> `jobPayload`, plus XPath Expression /
Statement Type / Set Explicit Nil. Output tree `$SubmitJob` -> `SubmitJobOutput`
-> jobId, result. Fault tree `SubmitJobFault` -> errorCode?, errorMessage?. No
async/callback-specific section exists; the async contract is runtime-only. A
process starter (Timer) shows Conversations and no Input/Fault tabs.

## Signal-In property page (signalin-activity, verified)

`SignalReceived` (after the Timer starter in the outline) tabs: General,
Description, Event, OTel Attributes, Output, Fault - no Input and no Advanced
tab. General: Name, Signal Name (`order-received`). Event: Event Timeout (seconds)
= 60, Activity Timeout (msec). Output: `SignalReceivedOutput` (signalId, payload).
Fault: `SignalReceivedFault` + `ActivityTimedOutException`. Registered as
type="Signalin" (no isEventSource/canCreateInstance in plugin.xml; ecore
activitytype "Signal-In") - an event source that waits inside a running process,
not a process starter.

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
