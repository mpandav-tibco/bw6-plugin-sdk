# SDK design

How palettekit grows from a one-activity prototype into a descriptor-driven SDK
for building any BusinessWorks 6 palette.

## Principles

1. **Describe intent, generate plumbing.** The plugin author writes palette,
   activity and schema metadata. Java/OSGi/EMF/p2 artifacts are generated.
2. **Stay native.** The output is ordinary BW design/model/runtime bundles, so
   Studio, the engine and existing tooling keep working.
3. **Logic is the only hand-written part.** Business logic lives in a
   generated class with a stable signature; everything around it is codegen.
4. **Fail at build time.** Every integration trap found so far is a check in
   `palettekit/verify.py`.
5. **One descriptor, many activities.** A palette is a list of activities and
   shared resources, not a single template.

## Descriptor grammar (SDK mode)

```yaml
palette:
  name: AcmeConnect
  displayName: ACME Connect
  package: com.acme.bw.connect
  namespace: http://ns.acme.com/bw/palette/connect
  version: 1.0.0
  provider: ACME Corp

sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string }
      - { name: apiKey, type: string }
      - { name: timeout, type: int, optional: true }

activities:
  - name: ReceiveEvent
    kind: starter          # starter | sync | async
    schema: inline         # inline | dynamic
    resource: ApiConnection
    output: [...]
  - name: LookupCustomer
    kind: sync
    schema: dynamic
  - name: SendRequest
    kind: async
    schema: inline
    resource: ApiConnection
    input: [...]
    output: [...]
```

`palettekit plan` renders this without generating:

```bash
./bin/palettekit plan -d examples/sdk-palette/palette.yaml
```

## Activity matrix

| kind | schema | runtime base | design artifacts | notes |
|---|---|---|---|---|
| `starter` | `inline` | `EventSource<N>` | palette entry, signature, output XSD, general section, SCR component | shared resource optional; output only |
| `starter` | `dynamic` | `EventSource<N>` | + input/output editor tabs, QName features | |
| `sync` | `inline` | `SyncActivity<N>` | palette entry, signature, input/output/fault XSD, general section, SCR component | the original prototype shape |
| `sync` | `dynamic` | `SyncActivity<N>` | + input/output editor tabs, QName features | Parse JSON style |
| `async` | `inline` | `AsyncActivity<N>` | palette entry, signature, input/output/fault XSD, general section, SCR component | `execute`, `postExecute`, `cancel` |
| `async` | `dynamic` | `AsyncActivity<N>` | + input/output editor tabs, QName features | |

Shared resources are supported by **every activity kind** (`starter`, `sync`,
`async`). They add design/model/runtime bundles and an SCR component that the
activity can inject with `@Property`.

## Generated artifacts

Per palette (once):

```
<base>.palette.<name>.design
<base>.palette.<name>.model
<base>.palette.<name>.runtime
+ three matching features
lib/bwextension.ini
p2 repository
```

Per activity:

```
design/schema/<Activity>Schema.xsd          (inline mode)
design/src/.../<activity>/<Activity>Signature.java
design/src/.../<activity>/<Activity>GeneralSection.java
design/src/.../<activity>/<Activity>{Input,Output}EditorSection.java   (dynamic)
design/src/.../<activity>/<Activity>SchemaEditorTree.java               (dynamic)
runtime/src/.../<Activity>{Sync,Async,EventSource}.java
runtime/OSGI-INF/<activity>.xml
plugin.xml entries: ActivityType, Signature, ActivityTypeConfigEMF, property sections
model: one EClass per activity (or one generic config EClass)
```

Per shared resource:

```
model EClass + package entry
design general section + palette entry
runtime resource class + SCR component
```

## Model strategy

Two options, decided by the implementation phase:

- **Generic config EClass** (fastest): one `ActivityConfig` EClass with the
  union of features (`TaxRate`, `InputElementQName`, `OutputElementQName`,
  `SharedResource`, ...). All activities point at it through
  `ActivityTypeConfigEMF` with different instance names.
- **Per-activity EClass** (cleaner): one EClass per activity with only its
  properties. Requires generating EMF model Java per activity.

PaletteKit now generates one EClass per activity as an independent bundle set
and merges the activities into one palette. A generic config EClass remains an
option if the bundle count becomes a problem.

## Dynamic schema mode

Reuses the verified recipe from `docs/LESSONS.md`:

- QName `EAttribute`s (`InputElementQName`, `OutputElementQName`)
- `AbstractInputEditorSection` / `AbstractOutputEditorSection`
- `SimpleSchemaTreeField` whose `getContainerInput()` queries the section
- compiled editor schema via `XSDUtility.createSchema` +
  `BWExtensionActivitySchema.compileSchema`
- explicit select/add/remove actions
- signature resolution through `ModelHelper.getXSDElementByQName`
- no static fallback in dynamic mode

## Runtime SPI

| kind | class | required methods |
|---|---|---|
| sync | `SyncActivity<N>` | `execute(N, ProcessContext<N>)` |
| async | `AsyncActivity<N>` | `execute(N, ProcessContext<N>, AsyncActivityController)`, `postExecute(Serializable, ProcessContext<N>)`, `cancel(ProcessContext<N>)` |
| starter | `EventSource<N>` | `init(EventSourceKind)`, `start`, `stop`, `destroy`, `isStarted` |

Shared resource fields are injected with `@Property` on the activity class.

## Tooling shape

**Decision: a standalone, headless core first, with an optional thin Eclipse
integration later.**

Why:

- the SDK must run in CI, on runtime-only hosts and in containers, without a
  Studio installation
- Business Studio is only needed for the final p2 install and for interactive
  testing; codegen, compilation and packaging do not need Eclipse
- a headless core avoids locking the SDK to a specific Studio/Eclipse version
- an Eclipse plugin can be added later as a UX layer (hot reload, palette
  preview, launch-config refresh) that calls the same core

So the core stays language-neutral and currently stays in **Python**; Java is
used only where BW itself provides the tooling (javac, p2 publisher/director,
Ant launch-target refresh).

## Tooling language

Python was chosen for the prototype because it is a **build-time code
generator**:

- available everywhere in the team's environment, no compile step
- excellent YAML/XML/zip/path libraries
- templates and generator logic are easy to read and extend in a review
- the expensive work (javac, p2 publishing, Studio install) is delegated to
  Java/BW anyway, so Python's runtime speed is irrelevant

Alternatives if the SDK later needs deeper Eclipse integration:

- **Java/Kotlin + Tycho/Maven**: best if the generator must run inside Studio
  or reuse EMF codegen directly; heavier iteration, but one language for SDK
  and generated code.
- **TypeScript/Node**: good packaging and CLI ergonomics; same distance from
  Eclipse internals as Python.
- **Go**: a single static CLI binary is attractive for distribution, but less
  convenient for YAML/XML templating and team contribution.

Recommendation: keep Python for the CLI/codegen and add a small Java helper
(or invoke EMF's own codegen) where Eclipse APIs are needed.

## Phases

| Phase | Scope | Status |
|---|---|---|
| 0 | one sync inline activity, install pipeline | done |
| 1 | structured schema from descriptor, verification, repo structure | done |
| 2 | dynamic Input/Output Editors | done |
| 3 | SDK descriptor (multi-activity, kinds, shared resources) + plan | done |
| 4 | activity kinds in the generator (`starter`/`sync`/`async`) | done |
| 4b | multi-activity codegen (modular per-activity bundles) | done |
| 5 | shared resource codegen + injection | done: activity binding + custom SR palette example |
| 6 | starter/async multi-activity Studio run matrix | built + installed, user testing |
| 7 | Advanced-tab codegen | done |
| 7b | EMF model Java from ecore/genmodel | done |
| 8 | JUnit 5 design-test extension | done |
| 9 | `palettekit dev` | partial: watch/rebuild loop done, embedded engine open |

## Open questions

- one generic config EClass vs per-activity EClasses
- how much of the runtime logic to scaffold (templates vs a `Logic` interface)
- shared resource packaging: same palette or separate bundle set
- how dynamic schemas are honoured at runtime for each activity kind
- signing / marketplace / contribution registry for distribution

## Remaining deep items

### Fully custom shared-resource palette

The activity side is done (picker + `@Property` injection + generated
`ApiConnection` payload). A custom resource type additionally needs:

**Model bundle**
- EMF `ecore`/`genmodel` for the resource configuration EClass
- generated package (EMF codegen already works in PaletteKit)
- `org.eclipse.emf.ecore.extension_parser` for the resource file extension,
  using `com.tibco.amf.model.sharedresource.jndi.util.JndiResourceFactoryImpl`

**Design bundle** (modelled on Kafka's shared resource)
- `com.tibco.amf.design.sr.core.sharedResourceExtension`
- `com.tibco.amf.design.sr.core.sharedResourceCreator` with an
  `ISharedResourceWizard`
- `com.tibco.bw.design.propertyType` + `propertyTypeToITBinding`
- `com.tibco.bw.sharedresource.common.design.BWSharedResource`
- `org.eclipse.ui.newWizards`, `org.eclipse.ui.editors`,
  `org.eclipse.ui.navigator.navigatorContent`
- wizard extending `SharedResourceWizard`
- editor extending `AbstractSREditor` with at least one `FormPage`

**Runtime bundle**
- `SharedResourceFactory` implementation (create/start/stop/update/delete)
- SCR component with `resource.type=<QName>`
- resource object registered as an OSGi service so activities can inject it

### Embedded engine for `palettekit dev`

Adopted design: follow the BW6 Maven plugin's local test engine instead of
`bwadmin`/domain mode.

The Maven plugin (reviewed in `bw6-plugin-maven`) does this:

1. builds a temporary Eclipse configuration directory
2. writes `config.ini` with `osgi.bundles` listing the BW runtime bundles plus
   the workspace BW projects
3. writes `dev.properties` mapping project bundle names to their build output
4. launches a plain Equinox JVM with the BW VM arguments:
   `-Dbw.appnode=BWEclipseAppNode`, `-Declipse.ignoreApp=true`,
   `-Dosgi.noShutdown=true`, `-configuration <temp>`, `-dev`,
   `-consoleLog -console -clean`
5. waits for `TIBCO-THOR-FRWK-300006: Started BW Application` in the engine log
6. sends OSGi commands through the engine HTTP console at
   `/bw/framework.json/osgi?command=...`

That is a self-contained engine: no domain, no persistence database, no BW
agent, no `bwadmin`. It is the right model for `palettekit dev --run` and for
runtime JUnit tests.

PaletteKit status:

- `palettekit dev`: watch/rebuild loop done
- `palettekit engine`: implemented - can reuse Studio's own launch
  configuration (`--studio-launch`), optionally replacing the application
  projects (`--app`), or build a runtime target from `runtime.target`
- headless WSDL package bootstrap is injected into the engine bundle list
- end-to-end app-start validation still in progress
