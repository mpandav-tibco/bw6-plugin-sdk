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
- it cannot decide how a connector uses the HTTP client's transport API - that is connector code (`GraphQLSupport` in this fixture).

So **do not change the SDK to force transport reuse**. If complete reuse is wanted, implement it in the GraphQL runtime template with the existing `HTTPClientTransportDriver` API, test it, and keep the fallback. If that is disproportionate, leave configuration reuse as-is and record it as a connector limitation.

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

## Conclusion

The SDK pipeline is validated end to end through the connector:

```
descriptor -> plan -> generated Eclipse projects -> EMF model
-> compiled bundles -> p2 repository -> Studio install
-> palette + shared resource visible and usable in Studio
```

The remaining connector polish (transport driver reuse, final auth cleanup) does **not** require SDK changes. The headless engine runtime harness, previously the last open SDK-level item, is now working end to end; see [ENGINE.md](ENGINE.md).
