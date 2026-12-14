# PaletteKit support matrix

What the prototype supports today, and where validation stops. The target is a descriptor-driven SDK for building BW6 custom palettes/plugins as a simplification of the PDK.

## Supported

| Area | Support |
|---|---|
| BW6 | 6.x, version auto-detected from the TIBCO/BW home; validated on BW 6.12 |
| OS | macOS aarch64 validated; Linux unit tests run in CI; Windows path/JRE handling exists but is not validated |
| Activity kinds | `sync`, `async`, `starter` (event source) |
| Schema modes | `inline` and `dynamic` (Input/Output Editor tabs) |
| Activities per palette | multiple; each generated as its own bundle set and merged |
| Shared resources | multiple per palette; model/design/runtime/features generated; activities can bind them by name, and fields can reference native BW resources |
| Shared-resource field types | string, password, int, long, short, boolean, float, double, decimal, object, array, file |
| Shared-resource features | default, label, tooltip, required/optional, moduleProperty, enum, section, control, hidden, placeholder, readOnly, priority, columns, group, valueMap, resource reference, `visibleWhen`/`enabledWhen`/`requiredWhen`, validation |
| Activity properties | General and Advanced tabs; text, password, combo, checkbox, radio |
| Descriptors | single-file and multi-file (`ref`) composition, `schemaVersion: 1` |
| Commands | `init`, `validate`, `plan`, `generate`, `build`, `install`, `uninstall`, `repair`, `dev`, `engine`, `test`, `ui`, `doctor`, `clean`, `schema`, `reference` |
| Headless engine | sync/starter/async activities, shared resources, `.bwt` suites, OSGi console, clean exit, JUnit 5 extension |

## Known limits

- Studio run coverage: multi-activity starter/async palettes are verified in the headless engine but still need the full Studio run matrix.
- Activity property UI is limited to text, password, combo, checkbox and radio; shared-resource fields support more controls (spinner, key/value table, file). Visibility rules cannot cross sections.
- Product-specific built-in TIBCO shared resources (JMS/JDBC/HTTP/SSL/Identity etc.) are not reimplemented; custom SR template packs follow the BW6 SR patterns instead.
- p2 profile operations are external and stateful. Install has preflight, filesystem rollback and best-effort restore; use `palettekit repair` and the [runbook](install-repair-runbook.md).
- Real BW Studio install E2E validation is environment-dependent (on-prem/gated).

## Compatibility contract

- Descriptor `schemaVersion` is validated (`1`).
- Generated artifacts follow the BW6/PDK plugin and shared-resource structure (ecore/genmodel/plugin.xml/MANIFEST.MF/features/p2).
- Changes are guarded by unit/integration/golden tests and the gated BW6 E2E smoke workflow.
