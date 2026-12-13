# SDK validation through the GraphQL connector

The GraphQL connector is a **test fixture for the SDK**, not the product. This
document separates what the SDK must provide from what is connector logic, so
we do not bend the SDK to fix one connector.

## What the SDK is responsible for

| SDK capability | Validated by | Status |
|---|---|---|
| Descriptor parsing and validation | `palettekit plan`, unit tests | done |
| Activity XSD generation | generated GraphQL schemas | done |
| Palette/design/model/runtime bundle generation | GraphQL palette build | done |
| EMF model generation from ecore/genmodel | model bundles built by EMF codegen | done |
| Multi-activity palette generation | GraphQL has 4 activities | done |
| Shared-resource model/design/runtime generation | GraphQL Client SR | done |
| Native design controls | binding text/password/spinner/check, resource viewers | done |
| Conditional visibility, hidden fields, value maps | auth sections, scheme/port, hidden transport fields | done |
| Key/value table control | Default Headers | done |
| p2 repository + Studio install | every rebuild/install cycle | done |
| Verification checks | `verify.py` + 70 unit tests | done |
| Documentation | user guide, descriptor, SDK, lessons, CLI reference | done |

## What is connector logic, not SDK

These belong to the GraphQL connector (or any connector), and the SDK should
not grow special cases for them:

- GraphQL request/response handling, JSON parsing, retries
- mapping GraphQL auth modes to BW Identity/OAuth resources
- choosing whether to use the native HTTP Client transport driver
- exact widget layout preferences

The SDK's job is to make these implementable in a generated scaffold, not to
implement them itself.

## The HTTP Client question

Can the SDK support complete HTTP Client reuse? Partially:

- The SDK can generate a resource-reference field and model attribute for any
  BW shared-resource QName (already does).
- The SDK can generate the activity-side resource lookup scaffold.
- The SDK cannot decide how a connector uses the HTTP client's transport API -
  that is connector code (`GraphQLSupport` in this fixture).

So: **do not change the SDK to force transport reuse**. If complete reuse is
wanted, implement it in the GraphQL runtime template with the existing
`HTTPClientTransportDriver` API, test it, and keep the fallback. If that turns
out to be disproportionate, leave configuration reuse as-is and record it as a
connector limitation.

## What this exercise already taught the SDK

Encoded in the generator, tests and `LESSONS.md`:

1. Bind the `SRAttributeBindingField`, not the inner control.
2. Always give binding fields layout data and a label.
3. Re-layout the section after visibility changes.
4. Wrap a field in a row composite so conditional visibility hides label and
   control together.
5. Prefer `BWSRFieldFactory` helpers over hand-built cells.
6. Resource viewers need the exact native QName **and** file extension.
7. Do not eagerly initialize dependent EMF packages (WSDL/bwext/bwbpel order).
8. One resource type per concept - remove legacy bundles.
9. Hidden model fields are useful: keep the EMF attribute, drop the UI.
10. Value maps and key/value tables are generic descriptor features.

## Conclusion

The SDK pipeline has been validated end to end through the connector:

```
descriptor -> plan -> generated Eclipse projects -> EMF model
-> compiled bundles -> p2 repository -> Studio install
-> palette + shared resource visible and usable in Studio
```

The remaining connector polish (transport driver reuse, final auth cleanup)
does **not** require SDK changes. The only open SDK-level item is the headless
engine runtime harness (`docs/ENGINE.md`).
