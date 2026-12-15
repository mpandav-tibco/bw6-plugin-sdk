# BW6 Native Integration Notes (SDK)

This document captures BW6-native patterns that PaletteKit-generated connectors should follow.

## 1. Shared Resource references (design-time)

- **Local palette SR reference**: descriptor property/field `resource: <SharedResourceName>` (or activity `resource:`).
- **External BW6 SR reference** (e.g. SSL Client, HTTP Client, Identity/Trust): use `resourceType` / `qname` with BW6 QName.
  - Example (BW6 SSL Client): `resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"`
- UI should render a BW `PropertyField` with the QName so Studio shows the native SR picker/navigation.

## 2. Module properties (design-time)

- Activity properties: use BW `PropertyField` (STRING/BOOLEAN/PASSWORD/INTEGER QNames) for module-property-capable fields.
- SR fields: use `SRAttributeBindingField` alongside the control for module-property picker.
- Ecore SR attributes should mark `isModelProperty="true"` (PaletteKit does this).

## 3. Conditional UI (visibleWhen)

- Descriptor supports `visibleWhen` / `showWhen` (and `enabledWhen` / `requiredWhen`) on shared-resource fields and on activity properties, with `field`, `equals`, `notEquals`, `in`.
- Use it for auth/ssl-dependent fields (e.g. show OAuth fields only for OAUTH2_CLIENT_CREDENTIALS, or an activity's `username`/`password` properties only when `authType` is BASIC).
- Current limitation: same-section control lookup (same tab for activity properties); cross-section rules need page-level coordination. On activity properties the controlling property must be a boolean/checkbox, a string text control or a combo/enum string property.

## 4. SSL/TLS runtime (BW6-native)

**Do not implement custom truststore handling as the primary path.** Prefer BW6 SSL Client SR.

BW6 API (6.12):
- `com.tibco.bw.sharedresource.trinity.ssl.client.runtime.SSLClientResource`
  - `getIdentityTrust()`
- `com.tibco.trinity.runtime.base.provider.identity.IdentityTrust`
  - `getSSLContext()`
  - `getHostnameVerifier()`

Runtime pattern:
1. Read selected SSL Client SR name from generated SR config.
2. Resolve `SSLClientResource` from OSGi by name (`name` / `service.pid` / `resource.name`).
3. Obtain `IdentityTrust` and apply `SSLContext`.
4. Configure hostname verification per BW behavior:
   - validation enabled => endpoint identification/hostname verification enabled (HTTPS)
   - validation disabled (dev only) => disable endpoint identification / use explicit fallback

Java `java.net.http.HttpClient` limitation: cannot plug `HostnameVerifier` directly; use `SSLParameters.setEndpointIdentificationAlgorithm(...)`. For full BW parity, consider BW HTTP/Jetty stack when required.

## 5. GraphQL connector mapping

- Client SR is the main SR (query/mutation/subscription client).
- Subscription is outbound (client) unless implementing a GraphQL server/listener.
- Use host/port/basePath/path model (BW HTTP style), not URL-only.
- Auth should be dropdown-driven with conditional fields.
- SSL should reference BW SSL Client SR; truststore path is not the native BW6 UX.

## 6. Validation checklist (real BW6)

- Build + install with PaletteKit.
- Restart Studio with `-clean` after bundle replacement.
- Create SR and verify: module property picker, conditional visibility, SSL Client SR picker, go-to navigation.
- Configure SSL Client SR (truststore/mTLS) and run runtime request.
- Confirm OSGi service lookup matches BW registration for SSLClientResource.
