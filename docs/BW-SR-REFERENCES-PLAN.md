# Plan: support for BW shared resources (SSL Client, Identity, OAuth, Proxy, HTTP Client)

Status: SSL Client support done (PR #19). Identity implemented (storage verified on BW 6.12, engine binding still open). OAuth, Proxy and HTTP Client SR not started.
Audience: an engineer picking this up with no prior context.

## 1. Goal

A connector SR should be able to use existing BW shared resources (HTTP Client, SSL
Client, Identity, OAuth, Proxy, Thread Pool...), driven entirely from `palette.yaml`:
the user picks a resource in Studio and the connector reads it at runtime.

## 2. What already works (PR #19)

SSL Client references work end to end (verified on BW 6.13: Keystore Provider ->
SSL Client -> GraphQL Client gives HTTP 200 against a self-signed HTTPS mock; without
the reference PKIX fails). Generation lives in `palettekit/sharedresource/`
(`sharedresource_generator.py` is a compatibility shim) with the activity bundle's
`com.tibco.bw.sharedresource.runtime` Import-Package entry from
`palettekit/generator_sections/resources.py`. Tests:
`tests/test_sharedresource_runtime.py`; reference implementation:
`examples/graphql-connector/logic/GraphQLTls.java`.

### How the picked name reaches the runtime (important, non-obvious)

- Resource viewer: SR file holds `<jndi:reference key="SslClient" type="..." value="<name>"/>`.
  Key = capitalised field name. Runtime config map gets `.resourceref.SslClient.value`.
  The field's own key (`sslClient`) stays **empty**. Always use `referenceName(...)`.
- Identity viewer: stored as `.identityReferences`, an `ArrayList<String[]>` of
  `[typeQName, name]`. Handled in `referenceName`, **never run end to end**.

## 3. Work items

Each type = (a) descriptor field, (b) adapter, (c) fixture, (d) engine test; no SDK
change is expected unless the test finds one.

### 3.1 Identity (start here, cheapest, also proves the identity viewer)

- BW class `com.tibco.bw.sharedresource.trinity.identity.subject.runtime.SubjectResource`
  (a class, not an interface): `getUserName()`, `getUserPassword()`; extensions
  `sipResource` (identity subject) and `userIdResource`. Use it for Basic auth,
  replacing the plain username/password fields when set.
- Verify: `.identityReferences` really arrives in the runtime config map for
  `viewer: identity`; if not, fix `referenceName`. BW stores the password obfuscated -
  check `getUserPassword()` returns plain text (the connector has a decrypt helper, PR #17).
- Fixture: a hand-written `.sipResource` (create one in Studio once and copy the XML).

Done: the GraphQL example has an optional Identity field (`sipResource`, identity
viewer) read by `GraphQLIdentity` through the reference, with fixtures in
`examples/graphql-connector/fixtures/`. Still open: binding into a running application,
the Studio picker, and `sipResource` vs `userIdResource` (BW's HTTP Proxy editor uses
the latter). Details: [SDK-VALIDATION.md](SDK-VALIDATION.md#identity-references).

### 3.2 OAuth Configuration

- BW public interface `OauthConfigurationResource` (`com.tibco.bw.sharedresource.oauth.runtime`):
  `getAccessToken()`, `getAccessTokenURL()`, `getClientID()`, `getClientSecret()`,
  `getScope()`, `getGrantType()`, `getOAuth20Service()`. It has its own SSL Client and
  Identity references: a two-level chain like Keystore Provider -> SSL Client.
- Use: replace the connector's own token code with `getAccessToken()`; decide what to do
  on 401 (does BW refresh itself?) and check token caching.
- Test: needs a token endpoint; the GraphQL mock server has `/token` (section 6).

### 3.3 HTTP Proxy

- BW class `HTTPProxyResource` in the BW http runtime jar (inspect with javap first);
  map it to the connector's proxy host/port/credentials.
- Test: run a trivial forwarding proxy and assert the request went through it.

### 3.4 Thread Pool and other types (JDBC, JMS...)

Same bind mechanism; low value for GraphQL, do only if needed.

### 3.5 HTTP Client SR (decide last)

BW's HTTP Client SR bundles SSL, Identity, OAuth, Proxy and Thread Pool and exposes
`HTTPClientDriverFactory`. Reusing it means replacing `java.net.http` in the connector
(and losing our retry, TLS and OAuth code); not recommended until 3.1-3.3 are done and
someone has looked at what the BW-internal driver API allows.

## 4. SDK hardening (independent of the types)

1. **Cross-section `visibleWhen`/`enabledWhen`/`requiredWhen` are silently ignored**
   (`fields_in_group`, `palettekit/sharedresource/sections/_rules.py`): support them or
   fail validation clearly (the SSL/TLS fields showed with scheme HTTP). Add the check in
   `palettekit/descriptor/validation.py` and `descriptor_schema.py`.
2. **Mandatory reference test** and **`verifyRemoteHostName`**: only the optional path is
   exercised end to end, and the SSL Client hostname check is left to java.net.http.
3. **Typed access**: the connector uses reflection; importing BW public interfaces needs
   Import-Package entries per type. Consider a generic descriptor key for extra imports.
4. **BW-internal API risk**: classes may differ between 6.12 and 6.13; record per-version
   results in `docs/support-matrix.md` (and update it plus `DESCRIPTOR.md` per type).

## 5. Decision needed from the owner

Keep the plain connector fields (trust store, key store, OAuth, user/password) next to the
BW reference, or drop them? Both is friendlier for tests and non-BW use but doubles the
UI; decide before 3.2 (OAuth has the most plain fields).

## 6. Test approach and tooling

Engine tests run headless on BW 6.13, port 8091 (never 8090, Studio's app node); generate
the app with `bwdesign` in a temp workspace. Run the unit suite with and without
`BW_HOME` (with it, generated resources are compiled against the BW jars). The mock
servers (`mock_gql.py`: HTTP 8089, TLS 8443, `/token`; `mock_ws.py`: 8092) and fixture
generators are not in the repo; moving them into `tests/` is part of this work.

- Debug logging: `-Dlogback.configurationFile=<file>` via
  `palettekit engine --custom-args-file`, with `com.tibco.bw.sharedresource`,
  `com.tibco.trinity`, `com.tibco` at DEBUG. Look for "Starting reference tracker",
  "All references resolved", "Created Shared Resource"; creation failures often show only
  as the warn line "No resource definition found".
- Fixture gotcha: a `.keystoreProviderResource` root must be
  `xsi:type="sp:CredentialSecurityProvider"` wrapping the keystore config, else
  `ClassCastException` (visible only at debug/warn level).

Before a PR: `python -m unittest discover -s tests` and `ruff check palettekit tests` pass.
