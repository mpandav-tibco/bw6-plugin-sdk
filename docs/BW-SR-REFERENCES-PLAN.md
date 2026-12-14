# Plan: support for BW shared resources (SSL Client, Identity, OAuth, Proxy, HTTP Client)

Status: SSL Client prototype done (PR #19). Identity implemented (storage verified on BW 6.12, engine binding still open). Other types not started.
Audience: an engineer picking this up with no prior context.

## 1. Goal

A connector's shared resource (SR) should be able to **use existing BW shared resources**
(HTTP Client, SSL Client, Identity, OAuth, Proxy, Thread Pool...), the way BW's own
HTTP Client SR does, with everything driven from `palette.yaml`. The user picks a BW
resource in Studio; the connector reads it at runtime. No hand-written wiring.

## 2. What already works (PR #19, branch `feat/sr-references`)

Declare a field with `resourceType` and `resourceFileExtension`:

```yaml
- name: sslClient
  type: string
  optional: true
  resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
  resourceFileExtension: sslClientResource
```

The SDK then generates (all in `palettekit/sharedresource_generator.py`):

- `ResourceReference get<Field>Reference()` on the generated `<Name>Resource` interface.
- In the Impl: `bind<Field>Reference` / `unbind<Field>Reference`, and `referenceName(...)`
  which recovers the picked resource name from the config map.
- In the Factory `buildHandler`: a `ResourceDependencyBuilder` with filter
  `(.name=<picked>)`, `ResourceReference.class`, DYNAMIC update policy, and
  `OPTIONAL_SINGULAR` when the field is `optional: true`, otherwise `MANDATORY_SINGULAR`.
- `generator_sections.py` adds `Import-Package: com.tibco.bw.sharedresource.runtime`
  to the activity bundle MANIFEST when the bound SR has a `resourceType` field.

The connector then calls `r.get<Field>Reference().getResource()` to get BW's object.
Reference implementation: `examples/graphql-connector/logic/GraphQLTls.java`
(SSL Client -> `getIdentityTrust().getSSLContext()`, by reflection).

Verified headless on BW 6.13: Keystore Provider -> SSL Client -> GraphQL Client gives
HTTP 200 against a self-signed HTTPS mock; the same app without the reference fails with
PKIX. Tests: `tests/test_sharedresource_runtime.py` (`ResourceReferenceTest`).

### How the picked name reaches the runtime (important, non-obvious)

- Resource viewer: SR file holds `<jndi:reference key="SslClient" type="..." value="<name>"/>`.
  Key = capitalised field name. Runtime config map gets `.resourceref.SslClient.value`.
  The field's own key (`sslClient`) stays **empty**. Always use `referenceName(...)`.
- Identity viewer: stored as `.identityReferences`, an `ArrayList<String[]>` of
  `[typeQName, name]`. Handled in `referenceName`, **never run end to end**.

## 3. Work items

Order is by value and risk. Each type = (a) a field in the connector descriptor,
(b) an adapter that reads BW's object, (c) a hand-authored fixture, (d) an engine test.
No SDK change is expected per type unless the test finds one.

### 3.1 Identity (start here, cheapest, also proves the identity viewer)

- BW class: `com.tibco.bw.sharedresource.trinity.identity.subject.runtime.SubjectResource`
  (a class, not an interface): `getUserName()`, `getUserPassword()`.
- File extensions: `sipResource` (identity subject), `userIdResource`.
- Use: Basic auth for the connector, replacing the plain username/password fields when set.
- Verify: `.identityReferences` really arrives in the config map at runtime when the
  field uses `viewer: identity`. If not, fix `referenceName` in the generator.
- Password: BW stores it obfuscated. Check `getUserPassword()` returns plain text;
  the connector already has a password decrypt helper from PR #17.
- Fixture: write a `.sipResource` by hand. Easiest route is to create one in Studio once
  and copy its XML.

Done so far: the GraphQL example has an optional Identity reference field
(`sipResource`, identity viewer), `GraphQLIdentity` reads
`SubjectResource.getUserName()`/`getUserPassword()` through the bound reference, and
`examples/graphql-connector/fixtures/` has a hand-written `.sipResource` plus a
GraphQL Client resource referencing it. Verified on BW 6.12 with BW's own EMF model
and `EMFToPropertyBagConverter`: an identity set arrives as `.identityReferences` =
`[[SubjectConfiguration QName, name]]`, which is what `referenceName(...)` reads, and
`SubjectResource.getUserPassword()` decrypts `#!`-prefixed values. Still open: BW
binding the resource into a running application (no engine run), the Studio picker, and
`sipResource` vs `userIdResource` (BW's HTTP Proxy editor uses the latter).

### 3.2 OAuth Configuration

- BW interface (public): `com.tibco.bw.sharedresource.oauth.runtime.OauthConfigurationResource`
  with `getAccessToken()`, `getAccessTokenURL()`, `getClientID()`, `getClientSecret()`,
  `getScope()`, `getGrantType()`, `getOAuth20Service()`.
- It has its own SSL Client and Identity references, so this is a two-level chain
  (same shape as the already-proven Keystore Provider -> SSL Client chain).
- Use: replace the connector's own token code (`GraphQL*` OAuth path) with `getAccessToken()`.
  Decide what to do on 401 (does BW refresh itself?). Check the token caching semantics.
- Test: needs a token endpoint. `mock_gql.py` has `/token`; see section 6.

### 3.3 HTTP Proxy

- BW class: `HTTPProxyResource` in the BW http runtime jar (inspect its getters with javap
  first; not yet looked at).
- Use: map to the connector's proxy host/port/credentials.
- Test: run a trivial forwarding proxy and assert the request went through it.

### 3.4 Thread Pool and other types (JDBC, JMS...)

Same bind mechanism. Low value for GraphQL; do only if a connector needs one.

### 3.5 HTTP Client SR (decide last)

BW's HTTP Client SR bundles SSL, Identity, OAuth, Proxy and Thread Pool and exposes
`HTTPClientDriverFactory`. Reusing it means replacing `java.net.http` in the connector,
so we lose our own retry, TLS and OAuth code. Not recommended until 3.1-3.3 are done
and someone has looked at what the driver API allows (it is BW-internal).

## 4. SDK hardening (independent of the types)

1. **Cross-section `visibleWhen`/`enabledWhen`/`requiredWhen` are silently ignored**
   (`fields_in_group`, `sharedresource_generator.py` around lines 1070-1130). Either
   support them or fail validation with a clear message. This caused the SSL/TLS fields to
   show with scheme HTTP. Add the check in `palettekit/validation` and `docs/SDK-VALIDATION.md`.
2. **Validate `resourceType` fields**: type QName shape, extension present, `optional`
   semantics. Today a typo only shows up as a warn-level log at runtime.
3. **Mandatory reference test**: only the optional path is exercised end to end.
4. **SSL Client `verifyRemoteHostName`** is not applied (java.net.http does its own check).
5. **Typed access**: today the connector uses reflection. For BW public interfaces
   (e.g. `OauthConfigurationResource`) we could import them instead; that needs
   Import-Package entries per type. Consider a descriptor key for extra imports, kept generic.
6. **BW-internal API risk**: classes are in `com.tibco.bw.sharedresource.*` jars and may
   differ between 6.12 and 6.13. Record per-version results in `docs/support-matrix.md`.
7. Update `docs/support-matrix.md` and `docs/DESCRIPTOR.md` for each type verified.

## 5. Decision needed from the owner

Keep the plain connector fields (trust store, key store, OAuth, user/password) next to the
BW reference, or drop them? Current behaviour: the BW reference wins when picked, the plain
fields are the fallback. Keeping both is friendlier for tests and non-BW use but doubles
the UI. Decide before 3.2, since OAuth has the most plain fields.

## 6. Test approach and tooling

Engine tests run headless on BW 6.13 (`C:\tibco\bw6\6.13`), port 8091 (never 8090, that is
Studio's app node).

- Generate the app with `bwdesign` (never in the SDK), always in a temp workspace.
- Mock servers: `mock_gql.py` (HTTP 8089, TLS 8443, `/token`) and `mock_ws.py` (8092).
  These and the fixture generators (`mkgql2.py`, `rune2e.sh`) live in
  `%TEMP%\pk\gql` on the original author's machine, **not in the repo**. Moving them into
  `tests/` is part of this work.
- Debug logging: pass `-Dlogback.configurationFile=<file>` through
  `palettekit engine --custom-args-file`, with `com.tibco.bw.sharedresource`,
  `com.tibco.trinity`, `com.tibco` at DEBUG. Look for "Starting reference tracker",
  "All references resolved", "Created Shared Resource". Failures to create a resource
  often show only as the warn line "No resource definition found".
- Fixture gotcha: a `.keystoreProviderResource` root must be
  `xsi:type="sp:CredentialSecurityProvider"` wrapping the keystore config, else
  `ClassCastException` (visible only at debug/warn level).
- Always run the unit suite with and without `BW_HOME` (with it, the generated resource
  is compiled against the BW jars).

## 7. Definition of done per type

- Descriptor field added; build and install succeed.
- Unit test for any generator change.
- Engine test: works with the BW resource picked; control run without it behaves as before;
  unavailable resource gives a clear typed fault.
- Studio check: picker shows only matching resources; new fields appear as designed.
- `docs/support-matrix.md` updated.
- PR per type, owner merges.

## 8. Repo rules for the engineer

See `AGENTS.md`. In short: branch from `main`, open a PR, never merge your own;
`python -m unittest discover -s tests` and `ruff check palettekit tests --select E9,F63,F7,F82`
must pass; SDK changes stay generic, connector behaviour stays in the connector;
never touch a running Studio or its port 8090; install with `--no-studio` while Studio is open.
