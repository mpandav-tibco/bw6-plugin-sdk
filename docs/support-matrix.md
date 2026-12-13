# PaletteKit Support Matrix (BW6 PDK SDK)

## Target
Descriptor-driven SDK for building BW6 custom palette/plugins (PDK simplification).

## Supported (current)
- **BW6:** 6.x (auto-detected from TIBCO/BW home; validated on BW 6.12 local install)
- **OS:** macOS, Linux, Windows (path/JRE/p2 URI handling is cross-platform; CI smoke on ubuntu/macos/windows)
- **Activity kinds:** `sync` (Synchronous), `async` (Asynchronous), `starter` (Process Starter/Event Source)
- **Shared resources:** generic custom SR framework (model/design/runtime/features)
  - Field types: string/password/int/long/short/boolean/float/double/decimal
  - Features: default, label, tooltip, required/optional, moduleProperty, enum
  - Nested objects (deep flatten) and scalar arrays
  - Array-of-objects (EMF containment model)
- **Descriptors:** single-file and multi-file (`ref`) composition, schemaVersion 1
- **Commands:** init, validate, plan, generate, build, install, uninstall, doctor, dev, engine (optional utility)

## Known limits (explicit)
- One shared resource per palette (current design rule).
- Product-specific built-in TIBCO SRs (JMS/JDBC/HTTP/SSL/Identity etc.) are not reimplemented; provide custom SR template packs following BW6 SR patterns.
- p2 profile operations are external/stateful; install has preflight + filesystem rollback + best-effort restore and install report.
- Real BW Studio install E2E validation is environment-dependent (on-prem/gated).

## Compatibility contract
- Descriptor schemaVersion is validated (`1`).
- Generated artifacts follow BW6/PDK plugin/SR structure (ecore/genmodel/plugin.xml/MF/features/p2).
- Changes should be guarded by unit/integration/golden tests and BW6 E2E smoke.
