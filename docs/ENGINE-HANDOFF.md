# Engine hand-off

**Resolved.** The headless engine starts a BW application end to end: `Started BW Application [GraphQLDemo.application:1.0.0]`, the mock GraphQL server records `POST /graphql 200`, `.bwt` suites run through `/bwut/tests/runtest`, starter/async activities and shared resources work, and the JUnit 5 extension starts and stops the engine. Current usage and acceptance status are in [ENGINE.md](ENGINE.md).

The original symptom was a BPEL deserialization failure:

```
TIBCO-BW-FRWK-500010: Unable to deserialize BW Process from resource
Caused by: ExceptionInInitializerError
Caused by: NullPointerException: Cannot invoke WSDLPackage.getExtensibilityElement()
  because "theWSDLPackage" is null
    at BwbpelPackageImpl.initializePackageContents(...)
```

Once `BwbpelPackage` fails static initialization it is permanently broken for that JVM, so every subsequent attempt fails with `NoClassDefFoundError`.

## Root causes that mattered

1. **EMF package registry bootstrap.** `BwbpelPackage` needs the WSDL `EPackage` registered before BW initializes it. The bootstrap must run synchronously at start level 1, register `org.eclipse.wst.wsdl.WSDLPackage` first and then the BW core packages, and must not eagerly initialize `BwbpelPackage`. It seeds both the singleton `EPackageRegistryImpl` and `OSGiEMFPackageRegistryManager.bundleFullPackageRegistryMap`, because the registry resolves through a bundle thread-local during module deployment and falls back to the singleton otherwise.
2. **Module bundle wiring.** The application module bundle's own EMF registry closure must contain the BPEL/WSDL packages. Staging application projects and adding `Import-Package: org.eclipse.wst.wsdl` plus `Require-Bundle: com.tibco.bw.core.model` to the module manifest fixes this.
3. **Java 17 module access.** The launch template needs the `--add-opens`/`--add-exports` flags from the Studio launch template. Without `--add-opens=java.base/java.lang`, JAXB's `Injector` fails to initialize and `/bwut/tests/runtest` returns HTTP 500.

Earlier experiments that did not fix it: the full Studio bundle pool, the AppNode bundle set, an import-closure resolver, scanning `plugin.xml` for packages, and registering only a few known packages. They are recorded in git history, not here.

## Known risks

- multiple bundle versions with the same symbolic name from palette/hotfix directories
- start-level ordering of BW framework bundles
- port 8090 collisions with a running Studio or mock server
- stale Studio launch configurations after a palette upgrade
- regression of the `--add-opens`/`--add-exports` flags (JAXB failure, HTTP 500 from `/bwut`)

## Pointers

- `palettekit/engine.py` and `engine_{discovery,config,launch,control,suite,test}.py` - implementation
- [ENGINE.md](ENGINE.md) - usage, architecture and acceptance criteria
- `tests/test_engine*.py` - unit and runtime tests
- `extensions/junit5` - JUnit 5 engine extension
- TIBCO references: `com.tibco.bw.thor.equinox.env` (provides `org.eclipse.core.runtime`), `com.tibco.tpcl.org.eclipse.wst.subset` (provides `org.eclipse.wst.wsdl`), `com.tibco.bw.core.model` (`BwbpelPackageImpl`)
