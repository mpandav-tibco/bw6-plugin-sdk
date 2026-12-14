# Shared-resource fixtures

Hand-written BW shared resources for the GraphQL demo application. They are real
BW6 resource files (a JNDI `namedResource` whose configuration is an EMF object),
not palette output, so a demo module can import them as-is.

| File | What it is |
|---|---|
| `Identity1.sipResource` | An Identity Provider (`{...identity/subject}SubjectConfiguration`) with user name `alice` and password `secret`. |
| `GraphQLClient.graphqlclientResource` | A GraphQL Client whose Identity Provider field references `Identity1` (an `identitySet` carrying an `IdentityReference` of type `SubjectConfiguration`). |

Both files were checked by loading them with BW 6.12's own EMF model and running
`com.tibco.bw.configuration.converter.sharedresource.EMFToPropertyBagConverter`
against them. The GraphQL Client yields

```
.identityReferences = [{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration, Identity1]
```

which is exactly what the generated `referenceName(config, type, attribute)` reads
to resolve the picked Identity Provider. Passwords are stored obfuscated by Studio
with a `#!` prefix; `SubjectResource.getUserPassword()` decrypts those and passes
plain values through, so the fixture uses a plain value.
