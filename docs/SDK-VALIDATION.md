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

Complete HTTP Client reuse is only partial: the SDK can generate a resource-reference field and model attribute for any BW shared-resource QName (it already does) plus the activity-side resource lookup scaffold, but it cannot decide how a connector uses the HTTP client's transport API - that is connector code (the `logic/` folder of the GraphQL example).

So **do not change the SDK to force transport reuse**. If complete reuse is wanted, implement it in the connector's `logic/` with the existing `HTTPClientTransportDriver` API, test it, and keep the fallback. If that is disproportionate, leave configuration reuse as-is and record it as a connector limitation.

## Identity references

A shared-resource field with `resourceViewer: identity` is stored by Studio in the resource's identity set, not under the field name. Verified on BW 6.12 by loading a hand-written `.sipResource` and `.graphqlclientResource` with BW's own EMF model and running `EMFToPropertyBagConverter` against them: the runtime configuration map contains

```
.identityReferences = [["{...identity/subject}SubjectConfiguration", "Identity1"]]
```

`referenceName(...)` in the generated resource reads exactly that list (type QName in `pair[0]`, picked resource name in `pair[1]`), so the dependency filter `(.name=<picked>)` receives the Identity Provider's name. BW's `SubjectResource` exposes `getUserName()` / `getUserPassword()`; the latter decrypts a `#!`-prefixed value and returns plain text unchanged. The GraphQL connector's `GraphQLIdentity` reads both through `getIdentityReference().getResource()`.

Still unverified: BW binding the `SubjectResource` into a running application and the Studio picker. BW's own HTTP Proxy editor uses `userIdResource` for the same viewer while this field uses `sipResource` (both hold `SubjectConfiguration`); which extension to offer is still open.

The design lessons behind the generated sections are collected in [LESSONS.md](LESSONS.md).

## Shared-resource reference validation

The BW shared-resource reference fields (`resourceType`, `resourceFileExtension`) and their conditional rules are validated when the descriptor loads, so a typo fails `palettekit validate`/`plan`/`build` instead of showing up as a runtime warn log.

| Check | Verified by |
|---|---|
| `resourceType` is `{namespace}LocalName` with a non-empty namespace and local name | `tests/test_sr_validation.py` |
| `resourceFileExtension` is required with `resourceType`, rejected without it, and must be a plain file extension | `tests/test_sr_validation.py` |
| A conditional rule may only reference a visible, readable field in its own section; cross-section, hidden, unknown and unreadable targets are rejected | `tests/test_sr_validation.py` |
| `optional: true` generates `OPTIONAL_SINGULAR`, the default generates `MANDATORY_SINGULAR` | `tests/test_sharedresource_runtime.py` |
| Generated resource declares bind/unbind methods and one BW dependency per reference | `tests/test_sharedresource_runtime.py` |
| Generated resource compiles against the BW jars (gated) | `tests/test_sharedresource_runtime.py` with `BW_HOME` and `javac` |

Open engine checks (BW 6.13 engine validation exists on the Windows setup; see [support-matrix.md](support-matrix.md)):

- the native picker lists only resources of the declared QName/extension and binds the picked one;
- an optional reference initializes without a pick, while a mandatory one stays unresolved until one is picked and then resolves;
- the `identity` viewer's `.identityReferences` storage;
- each BW type's own `getResource()` API (SSL Client is verified end to end; Identity, OAuth Configuration, HTTP Proxy and HTTP Client are not);
- behavior of the BW-internal shared-resource classes across 6.12 and 6.13.

## Real-Studio UI sweep

The SWTBot sweep in `tools/qa-studio-ui-macos/` runs every PaletteKit example palette
in a real TIBCO Business Studio 6.12 session (headless launch, JUnit XML, auto-exit) and
asserts actual controls, sections and behavior; `QUEUE.md` tracks the per-case pass
state. (`examples/sharedresource-apiconnection` is excluded by design: it is a
hand-built fixture, not a PaletteKit palette.) It covers activity pages and widgets - property controls, rules, tabs, custom sections, SR/identity pickers, dynamic-schema editors, imported schemas, starter/async/signal-in structure, multi-SR palettes - with the evidence in `COVERAGE.md` and a summary in [support-matrix.md](support-matrix.md). In-Studio process execution is not part of the sweep.

## Conclusion

The SDK pipeline is validated end to end through the connector: descriptor -> plan -> generated Eclipse projects -> EMF model -> compiled bundles -> p2 repository -> Studio install -> palette and shared resource visible and usable in Studio.

The remaining connector polish (transport driver reuse, final auth cleanup) does **not** require SDK changes. The headless engine runtime harness, previously the last open SDK-level item, is now working end to end; see [ENGINE.md](ENGINE.md).
