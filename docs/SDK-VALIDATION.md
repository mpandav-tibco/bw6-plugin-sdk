# SDK validation through the GraphQL connector

The GraphQL connector is a **test fixture for the SDK**, not the product. This document separates what the SDK must provide from what is connector logic, so we do not bend the SDK to fix one connector.

## What the SDK is responsible for

| SDK capability | Validated by | Status |
|---|---|---|
| Descriptor parsing and validation | `palettekit plan` / `validate`, unit tests | done |
| Activity XSD generation | generated GraphQL schemas | done |
| Palette/design/model/runtime bundle generation | GraphQL palette build | done |
| EMF model generation from ecore/genmodel | model bundles built by EMF codegen | done |
| Multi-activity palette generation | GraphQL has 4 activities | done |
| Shared-resource model/design/runtime generation | GraphQL Client SR | done |
| Native design controls | binding text/password/spinner/check, resource viewers | done |
| Identity reference fields (`resourceViewer: identity`) | generator tests, BW 6.12 EMF property-bag check | storage verified, engine binding not run |
| Conditional visibility, hidden fields, value maps | auth sections, scheme/port, hidden transport fields | done |
| Key/value table control | Default Headers | done |
| p2 repository + Studio install | every rebuild/install cycle | done |
| Verification checks | `verify.py` + unit tests | done |

## What is connector logic, not SDK

These belong to the GraphQL connector (or any connector), and the SDK should not grow special cases for them:

- GraphQL request/response handling, JSON parsing, retries
- mapping GraphQL auth modes to BW Identity/OAuth resources
- choosing whether to use the native HTTP Client transport driver
- exact widget layout preferences

The SDK's job is to make these implementable in a generated scaffold, not to implement them itself.

## The HTTP Client question

Can the SDK support complete HTTP Client reuse? Partially:

- it can generate a resource-reference field and model attribute for any BW shared-resource QName (already does);
- it can generate the activity-side resource lookup scaffold;
- it cannot decide how a connector uses the HTTP client's transport API - that is connector code (the `logic/` folder of the GraphQL example).

So **do not change the SDK to force transport reuse**. If complete reuse is wanted, implement it in the connector's `logic/` with the existing `HTTPClientTransportDriver` API, test it, and keep the fallback. If that is disproportionate, leave configuration reuse as-is and record it as a connector limitation.

## Identity references

A shared-resource field with `resourceViewer: identity` is stored by Studio in the
resource's identity set, not under the field name. Verified on BW 6.12 by loading a
hand-written `.sipResource` and `.graphqlclientResource` with BW's own EMF model and
running `EMFToPropertyBagConverter` against them: the runtime configuration map
contains

```
.identityReferences = [["{...identity/subject}SubjectConfiguration", "Identity1"]]
```

`referenceName(...)` in the generated resource reads exactly that list (type QName in
`pair[0]`, picked resource name in `pair[1]`), so the dependency filter
`(.name=<picked>)` receives the Identity Provider's name. BW's `SubjectResource`
exposes `getUserName()` / `getUserPassword()`; the latter decrypts a `#!`-prefixed
value and returns plain text unchanged. The GraphQL connector's `GraphQLIdentity`
reads both through `getIdentityReference().getResource()`.

Not verified here: BW binding the `SubjectResource` into a running application (the
headless engine was not run for this change) and the Studio picker. BW's own HTTP
Proxy editor uses `userIdResource` for the same viewer while this field uses
`sipResource` (both hold `SubjectConfiguration`); which extension to offer is still
open.

## Lessons folded back into the SDK

These are encoded in the generator, tests and [LESSONS.md](LESSONS.md):

- bind the `SRAttributeBindingField`, not the inner control; always give it layout data and a label
- re-layout the section after visibility changes and wrap conditional fields in a row composite
- prefer `BWSRFieldFactory` helpers over hand-built cells
- resource viewers need the exact native QName **and** file extension
- do not eagerly initialize dependent EMF packages (WSDL/bwext/bwbpel order)
- one resource type per concept - remove legacy bundles
- hidden model fields are useful: keep the EMF attribute, drop the UI
- value maps and key/value tables are generic descriptor features

## Shared-resource reference validation

The BW shared-resource reference fields (`resourceType`, `resourceFileExtension`) and
their conditional rules are validated when the descriptor loads, so a typo fails
`palettekit validate`/`plan`/`build` instead of showing up as a runtime warn log.

| Check | Verified by |
|---|---|
| `resourceType` is `{namespace}LocalName` with a non-empty namespace and local name | `tests/test_sr_validation.py` |
| `resourceFileExtension` is required with `resourceType`, rejected without it, and must be a plain file extension | `tests/test_sr_validation.py` |
| A conditional rule may only reference a visible, readable field in its own section; cross-section, hidden, unknown and unreadable targets are rejected | `tests/test_sr_validation.py` |
| `optional: true` generates `OPTIONAL_SINGULAR`, the default generates `MANDATORY_SINGULAR` | `tests/test_sharedresource_runtime.py` |
| Generated resource declares bind/unbind methods and one BW dependency per reference | `tests/test_sharedresource_runtime.py` |
| Generated resource compiles against the BW jars (gated) | `tests/test_sharedresource_runtime.py` with `BW_HOME` and `javac` |

Still needs a BW 6.13 engine test (not available on the 6.12-only machine):

- the native picker lists only resources of the declared QName/extension and binds the picked one;
- an optional reference initializes without a pick, while a mandatory one stays unresolved until one is picked and then resolves;
- the `identity` viewer's `.identityReferences` storage;
- each BW type's own `getResource()` API (SSL Client is verified end to end; Identity, OAuth Configuration, HTTP Proxy and HTTP Client are not);
- behavior of the BW-internal shared-resource classes across 6.12 and 6.13.

## Real-Studio UI sweep

`tools/qa-studio-ui-macos/` contains an SWTBot harness that runs each
example in a real TIBCO Business Studio 6.12 session (headless `-clean` launch,
JUnit XML report, auto-exit) and asserts actual controls/sections/behavior. The
queue (`QUEUE.md`) covers all example palettes plus the ui-showcase and an
sr-packs fixture. Run one case with:

```bash
tools/qa-studio-ui-macos/run.sh <TestClass> <WorkspaceTemplate> [ConfigFile]
```

Build/deploy the harness with `tools/qa-studio-ui-macos/build.sh`. The run/build
scripts serialize on a shared lock so only one Studio instance runs at a time.

Verified by this sweep: property controls (text/password/spinner/checkbox/radio/
combo/valueMap/file/directory/datetime/key-value/typed table/activity reference/
button), rules (`visibleWhen`/`enabledWhen`/`requiredWhen`/validation/tooltip/
read-only/hidden/placeholder), tabs/groups/custom tab/custom SR section/test
connection, SR/identity pickers and module-property markers, dynamic-schema
editor tabs, imported XSD/WSDL field rendering, starter/async/signal-in page
structure, SR inheritance and multi-SR palettes. Also verified: typed-table
cell edit + save/reopen persistence, `priority` render order, the
`resourceViewer` link (opens the referenced resource editor for Identity
Provider and SSL Client) and `valuesFrom` combo refresh (see
`tools/qa-studio-ui-macos/COVERAGE.md` and `FINDINGS.md`).

## Conclusion

The SDK pipeline is validated end to end through the connector:

```
descriptor -> plan -> generated Eclipse projects -> EMF model
-> compiled bundles -> p2 repository -> Studio install
-> palette + shared resource visible and usable in Studio
```

The remaining connector polish (transport driver reuse, final auth cleanup) does **not** require SDK changes. The headless engine runtime harness, previously the last open SDK-level item, is now working end to end; see [ENGINE.md](ENGINE.md).
