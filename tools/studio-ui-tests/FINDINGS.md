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
- Activity editor: property tabs, typed table with add row, filtered activity
  reference, checkbox, radio, button handler dialog - confirmed (ui-showcase);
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

## Not verified in Studio

- `valuesFrom` combo refresh (graphql-connector): the Operation Name combo exists with
  the right tooltip and shows the model value, but it never repopulated from the
  selected GraphQL Client's `Operations` field in Studio. `Operations` was confirmed
  persisted in the saved `.graphqlclientResource`. Suspected generator lookup mismatch:
  the resource picker creates a `GraphqlClientProperty` process property while the
  generated refresh resolves the BPEL variable by the exact shared-resource name
  (`BWResourceUtil.getSharedResourceEObject(input, "GraphQLClient")`); an in-place
  rename of that variable does not stick in Studio. Asserted: combo exists, tooltip,
  current value. NOT asserted: items refresh. Investigate/fix before documenting
  valuesFrom as working.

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
