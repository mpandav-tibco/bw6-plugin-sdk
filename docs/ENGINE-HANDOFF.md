# Headless engine hand-off

> **Resolved.** The engine now starts `GraphQLDemo` end to end:
> `Started BW Application [GraphQLDemo.application:1.0.0]`, and the mock
> GraphQL server recorded `POST /graphql 200`.
>
> Three fixes made the difference:
> 1. the EMF bootstrap bundle registers lazy package descriptors into both the
>    singleton registry and `OSGiEMFPackageRegistryManager.bundleFullPackageRegistryMap`;
> 2. the engine stages application projects and adds
>    `Import-Package: org.eclipse.wst.wsdl` and
>    `Require-Bundle: com.tibco.bw.core.model` to the module manifest, so the
>    module bundle's own EMF registry closure contains the BPEL/WSDL packages;
> 3. the launch template carries the Java 17 `--add-opens`/`--add-exports` flags
>    from the Studio launch template. Without `--add-opens=java.base/java.lang`
>    JAXB's `Injector` fails to initialize and `/bwut/tests/runtest` returns 500.
>
> The analysis below is kept as the debugging record.

What is still missing and how to reproduce it.

## Context

PaletteKit generates and installs BW6 palettes. The headless engine should start a BW
application with an installed palette without Business Studio.

The engine implementation is `palettekit/engine.py` (single implementation, CLI:
`palettekit engine`). It is the consolidated `bwtestctl` code.

## Current state

Works:

- Equinox framework starts
- BW AppNode starts
- BW application deploys and its bundle dependencies resolve
- OSGi/REST control and `/bwut` test execution are wired
- Engine can reuse a Studio launch configuration (`--source studio` / `--studio-launch`)

Does not work:

- BW process deserialization. The application fails before any activity runs.

## Reproduction

Environment: BW 6.12, Business Studio 4.0, macOS aarch64, Java 17 from the TIBCO JRE.

A Studio workspace was prepared at:

```
/private/var/folders/kj/cd3nty6n14q2mv1lcy243vym0000gn/T/opencode/engine_ws
```

It contains `GraphQLDemo`, `GraphQLDemo.application`, and a Studio-generated
`.com.tibco.bw.rad/BWApplication.launch` + `.metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini`.

Command:

```bash
cd /Users/milindpandav/git/tibco-platform/palettekit
./bin/palettekit engine --bw-home /Users/milindpandav/tibco_home/bw6/6.12 \
  --workspace /private/var/folders/kj/cd3nty6n14q2mv1lcy243vym0000gn/T/opencode/engine_ws \
  --studio-launch \
  --app /private/var/folders/kj/cd3nty6n14q2mv1lcy243vym0000gn/T/opencode/engine_ws/GraphQLDemo \
  --app /private/var/folders/kj/cd3nty6n14q2mv1lcy243vym0000gn/T/opencode/engine_ws/GraphQLDemo.application \
  --timeout 300
```

The engine log is written under `/private/var/folders/kj/.../palettekit-engine-*/engine.log`.

## Failure

After `All Application dependencies are resolved for Application [GraphQLDemo.application:1.0.0]`:

```
TIBCO-BW-FRWK-500010: Unable to deserialize BW Process from resource
[bundleentry://.../Processes/graphqldemo/MainProcess.bwp]
Caused by: java.lang.ExceptionInInitializerError
Caused by: java.lang.NullPointerException:
  Cannot invoke "org.eclipse.wst.wsdl.WSDLPackage.getExtensibilityElement()"
  because "theWSDLPackage" is null
    at com.tibco.bw.core.model.bwbpel.impl.BwbpelPackageImpl.initializePackageContents(BwbpelPackageImpl.java:191)
    at com.tibco.bw.core.model.bwbpel.BwbpelPackage.<clinit>(BwbpelPackage.java:61)
```

Once `BwbpelPackage` fails static initialization it is permanently broken for that JVM
(`NoClassDefFoundError: Could not initialize class ...`), so later attempts cannot recover.

## Root cause chain

`BwbpelPackageImpl.initializePackageContents()` does roughly:

```java
WSDLPackage theWSDLPackage = (WSDLPackage)
    EPackage.Registry.INSTANCE.getEPackage("http://www.eclipse.org/wsdl/2003/WSDL");
...
bwExtensionElementEClass.getESuperTypes().add(theWSDLPackage.getExtensibilityElement());
```

So the WSDL `EPackage` must already be in `EPackage.Registry`.

The registry is `com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry`
(set with `-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE=...`). Its
`getEPackage()` delegates to `getRegistry()`:

- if a bundle is set in an `InheritableThreadLocal`, it resolves through the
  bundle's EMF package registry service;
- otherwise it falls back to a plain static `EPackageRegistryImpl`.

Correction from decompiling `BWModuleEventHandler.deployModule`: the deployment
thread **does** set the thread-local to the BW module bundle before deserializing:

```java
OSGiEnabledPackageRegistry.setThreadLocalBundle(moduleBundle);
...
deserialize process
...
OSGiEnabledPackageRegistry.setThreadLocalBundle(previous);
```

So the lookup uses the **module bundle's** package registry, not the singleton
registry. Populating the singleton registry cannot fix this. The module bundle's
wiring must make `org.eclipse.wst.wsdl` visible (for example an
`Import-Package: org.eclipse.wst.wsdl` in the module MANIFEST.MF), or the
thread-local must be cleared before BPEL deserialization.

`OSGiEMFPackageRegistryManager.getBundleEMFPackageRegistry(bundle)` returns a
lazily created **empty** `EPackageRegistryImpl` for the bundle. It is populated
by `initBundleEMFPackageRegistry(...)`, which walks the bundle's dependency
closure and calls `loadLocalPackageRegistry(...)` for each bundle's
`generated_package` extensions. If that init did not run for the module bundle,
the registry is empty and WSDL is null even though the bundle is installed.

`org.eclipse.wst.wsdl.WSDLPackage` is provided by
`com.tibco.tpcl.org.eclipse.wst.subset` (nested `org.eclipse.wst.wsdl-1.3.1.jar`,
`Bundle-ClassPath`). It exports `org.eclipse.wst.wsdl` and has a
`generated_package` extension in its `plugin.xml`.

## What has been tried

| Attempt | Result |
|---|---|
| Studio launch config as engine base | app deployed; WSDL NPE |
| Full Studio bundle pool | many unrelated unresolved bundles; WSDL NPE |
| AppNode bundle set (174 bundles) | palette bundles unresolved; console unresolved |
| Import-closure resolver from AppNode set | 258 bundles, but still unresolved JRE/IBM/log4j/firefly packages |
| EMF bootstrap scanning `plugin.xml` | only 121 plugin.xml read, 1 package matched |
| Known-package bootstrap (WSDL, bwext, bwproperty, activityconfig) | 3 packages registered, but `BwbpelPackage` still failed |
| Removing eager `BwbpelPackage` registration | correct, but WSDL still not present when BW initializes it |
| Maven `bwtest` goal (TIBCO plugin) | reproduced the same WSDL NPE |
| Another agent's `bwtestctl` on GraphQLDemo | reproduced the same WSDL NPE |

A run was reported by another agent as successful for `PriceOrderDemo`. That has not
been reproduced here with `GraphQLDemo`; the difference may be the process content,
the source of the runtime configuration, or a different workspace.

## What is missing

The core missing piece is: **populate the EMF package registry (or set the bundle
thread-local) before BW's BPEL deserializer runs, in a bare Equinox runtime.**

Concrete options, in order of preference:

1. **Find and reuse the real mechanism.**
   `OSGiEnabledPackageRegistry.setThreadLocalBundle(...)` is called somewhere in
   Studio. Search the Studio/BW bundles for callers and for
   `OSGiEMFPackageRegistryManager`. If that manager can be initialized in the
   engine, the registry will resolve packages through OSGi as designed and the
   manual bootstrap becomes unnecessary.

2. **Fix the bootstrap to be complete and early.**
   - it must run synchronously at start level 1 (already changed);
   - it must register WSDL before anything touches `BwbpelPackage`;
   - it must not eagerly initialize `BwbpelPackage`;
   - the scan must cover all bundles (currently only 121 `plugin.xml` are found;
     find out why - `Bundle.getEntry("plugin.xml")` misses many bundles);
   - verify registered URIs by logging them.

3. **Add the WSDL provider explicitly and verify resolution.**
   `com.tibco.tpcl.org.eclipse.wst.subset` is in `system/shared`. Confirm it is
   RESOLVED/ACTIVE in the engine framework (`ss` / `diag`) and that
   `org.eclipse.wst.wsdl` is wired to `com.tibco.bw.core.model`.

4. **Use the Studio source.**
   The Studio launch config is the only source that has run BW apps successfully on
   this machine. If the engine reuses it unchanged (no app substitution) the
   CircuitBreakerDemo app starts. The failure appears when substituting our app.
   Compare the two launch configurations bundle by bundle.

## Acceptance

Engine item is done when:

1. `palettekit engine --studio-launch --app GraphQLDemo --app GraphQLDemo.application`
   prints `Started BW Application [GraphQLDemo.application...]`.
2. The GraphQL Query activity returns `status=200` against
   `examples/graphql-query/mock_server.py`.
3. `--osgi-command "ss com.acme.bw.graphql"` works.
4. A `.bwt` suite runs through `/bwut/tests/runtest`.
5. Ctrl+C stops the JVM within 10 seconds.

## Useful pointers

- `palettekit/engine.py` - engine implementation
- `palettekit/docs/ENGINE.md` - full requirements and architecture
- `bw-test-cli/bwtestctl` - original standalone CLI (same code lineage)
- `bw6-plugin-maven-2.11.4/Source/bw6-maven-plugin` - TIBCO reference implementation
  (`test/setuplocal/ConfigFileGenerator.java`, `EngineRunner.java`,
  `EngineLaunchConfigurator.java`, `BWTestExecutor.java`)
- `com.tibco.bw.thor.equinox.env` - provides `org.eclipse.core.runtime` in the runtime
- `com.tibco.tpcl.org.eclipse.wst.subset` - provides `org.eclipse.wst.wsdl`
- `com.tibco.bw.core.model` - contains `BwbpelPackageImpl` and `BwextPackage`
