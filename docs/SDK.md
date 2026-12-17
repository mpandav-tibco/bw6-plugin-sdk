# SDK design

How PaletteKit grows from a single-activity generator into a descriptor-driven SDK for building any BusinessWorks 6 palette: what the generator is responsible for, which activity shapes it covers and what is still open.

## Principles

1. **Describe intent, generate plumbing.** The plugin author writes palette, activity and schema metadata. Java/OSGi/EMF/p2 artifacts are generated.
2. **Stay native.** The output is ordinary BW design/model/runtime bundles, so Studio, the engine and existing tooling keep working.
3. **Logic is the only hand-written part.** Business logic lives in `logic/<Activity>SynchronousActivity.java`, created once and never overwritten, implementing one typed method; everything around it is regenerated (see [activity logic](ACTIVITY-LOGIC.md)).
4. **Fail at build time.** Every integration trap found so far is a check in `palettekit/verify.py`.
5. **One descriptor, many activities.** A palette is a list of activities and shared resources, not a single template.

The descriptor vocabulary is documented in [DESCRIPTOR.md](DESCRIPTOR.md). A full example is `examples/sdk-palette/palette.yaml`:

```bash
./bin/palettekit plan -d examples/sdk-palette/palette.yaml
```

## Activity matrix

| kind | schema | runtime base | design artifacts | notes |
|---|---|---|---|---|
| `starter` | `inline` | `EventSource<N>` | palette entry, signature, output XSD, general section, SCR component | shared resource optional; output only |
| `starter` | `dynamic` | `EventSource<N>` | + input/output editor tabs, QName features | |
| `signalin` | `inline`/`dynamic` | `EventSource<N>` | as `starter`; `plugin.xml` type `Signalin`, ecore activity type Signal-In | event source that is not a process starter (no `isEventSource`/`canCreateInstance`) |
| `sync` | `inline` | `SyncActivity<N>` | palette entry, signature, input/output/fault XSD, general section, SCR component | the original activity shape |
| `sync` | `dynamic` | `SyncActivity<N>` | + input/output editor tabs, QName features | Parse JSON style |
| `async` | `inline` | `AsyncActivity<N>` | palette entry, signature, input/output/fault XSD, general section, SCR component | `execute`, `postExecute`, `cancel` |
| `async` | `dynamic` | `AsyncActivity<N>` | + input/output editor tabs, QName features | |

Shared resources are supported by **every activity kind** (`starter`, `sync`, `async`). They add design/model/runtime bundles and an SCR component that the activity can inject with `@Property`. Multiple shared resources per palette are supported.

## Generated artifacts

Per palette (once):

```
<base>.palette.<name>.design                       one, every activity
<base>.palette.<name>.design.feature
<base>.palette.<name>.model
<base>.palette.<name>.runtime
<base>.palette.<name>.model.feature                model + runtime bundles
lib/bwextension.ini
p2 repository
```

Per activity (inside the palette bundles):

```
design/schema/<Activity>Schema.xsd          (inline mode)
design/src/.../<activity>/<Activity>Signature.java
design/src/.../<activity>/<Activity>GeneralSection.java
design/src/.../<activity>/<Activity>AdvancedSection.java   (only when the activity declares advanced properties)
design/src/.../<activity>/<Activity>{Input,Output}EditorSection.java   (dynamic)
design/src/.../<activity>/<Activity>SchemaEditorTree.java               (dynamic)
runtime/src/.../<activity>/<Activity>{Sync,Async,EventSource}.java
runtime/OSGI-INF/<activity>.xml
plugin.xml entries: ActivityType, Signature, ActivityTypeConfigEMF, property sections
model: one EClass per activity (own package and nsURI inside the one model bundle)
```

Per shared resource:

```
model EClass + package entry
design general section + palette entry
runtime resource class + SCR component
```

## Model strategy

PaletteKit generates one EClass per activity, each with its own Java package and ecore nsURI, and merges them into ONE model bundle and ONE runtime bundle per palette. BW resolves a palette by a single capability name and Studio/AppNode loads only its own model bundle, so per-activity model/runtime bundles cannot work. The design bundle is one bundle too: it registers every activity, with the palette drawer declared once.

## Dynamic schema mode

Dynamic activities add Input/Output Editor tabs backed by QName `EAttribute`s and the compiled editor schema. The full recipe - `AbstractInputEditorSection`, `SimpleSchemaTreeField`, `XSDUtility.createSchema`, explicit select/add/remove actions and signature resolution through `ModelHelper.getXSDElementByQName` - is in [LESSONS.md](LESSONS.md).

## Runtime SPI

| kind | class | required methods |
|---|---|---|
| sync | `SyncActivity<N>` | `execute(N, ProcessContext<N>)` |
| async | `AsyncActivity<N>` | `execute(N, ProcessContext<N>, AsyncActivityController)`, `postExecute(Serializable, ProcessContext<N>)`, `cancel(ProcessContext<N>)` |
| starter | `EventSource<N>` | `init(EventSourceKind)`, `start`, `stop`, `destroy`, `isStarted` |

Shared resource fields are injected with `@Property` on the activity class.

## Tooling

**Decision: a standalone, headless core first, with an optional thin Eclipse integration later.** The SDK must run in CI, on runtime-only hosts and in containers without Studio; codegen, compilation and packaging do not need Eclipse. A future Eclipse plugin would be a UX layer (hot reload, palette preview, launch-config refresh) over the same core.

The core is in **Python** because it is a build-time code generator: YAML/XML/zip/path libraries are readily available, there is no compile step and the generator is easy to review. Java is used only where BW provides the tooling (javac, the p2 publisher/director and Ant launch-target refresh). Alternatives if deeper Eclipse integration is ever needed: Java/Kotlin with Tycho/Maven (one language for SDK and generated code), TypeScript/Node (good CLI ergonomics) or Go (single static binary, weaker templating).

## Phases

| Phase | Scope | Status |
|---|---|---|
| 0 | one sync inline activity, install pipeline | done |
| 1 | structured schema from descriptor, verification, repo structure | done |
| 2 | dynamic Input/Output Editors | done |
| 3 | SDK descriptor (multi-activity, kinds, shared resources) + plan | done |
| 4 | activity kinds in the generator (`starter`/`sync`/`async`) | done |
| 4b | multi-activity codegen (one design, one model and one runtime bundle; two features) | done |
| 5 | shared resource codegen + injection | done: multiple SRs, native references, custom SR palette example |
| 6 | starter/async multi-activity Studio run matrix | engine run verified; Studio verified for 01/03/04 (sync + shared resources, BW 6.12 HF05); starter/Signal-In Studio runs to confirm |
| 7 | Advanced-tab codegen | done |
| 7b | EMF model Java from ecore/genmodel | done |
| 8 | JUnit 5 design-time and engine test extension | done |
| 9 | `palettekit dev` | partial: watch/rebuild loop done, engine-backed run/hot reload not wired |
| 10 | browser designer UI (`palettekit ui`) | done |
| 11 | typed async/starter logic, activity-property conditional rules | done |
| 12 | PDK parity: Signal-In kind, file/directory/datetime/table/activity-reference controls, custom property tabs, generated docs, distribution packaging, per-activity unit tests | done (Studio verified for spinner/checkbox, tabs, button and shared-resource editor/Test Connection; file/directory/datetime/table/activity-reference rendering still unverified) |
| 13 | descriptor inheritance: `abstract` templates + single-parent `extends` for activities and shared resources, resolved at load time | done |

The authoritative capability and platform limits are in
[support-matrix.md](support-matrix.md); engine-specific risks are in
[ENGINE.md](ENGINE.md#known-risks). Open work is in the roadmap below.

## Roadmap

Open work, not yet scheduled:

- Studio run matrix for multi-activity starter/async/Signal-In palettes and for
  the remaining design-time controls (file/directory/datetime/table/
  activity-reference; the headless engine and BW compilation already cover
  them). Sync activities, shared resources, spinner/checkbox, tabs and the
  button control are verified in Studio on Windows (BW 6.12 HF05).
- Engine-backed `palettekit dev` (hot reload).
- Cross-section rules for shared-resource fields.
- Honouring dynamic schema selections at runtime.
- Verify the generated Universal Installer files (BOM, silent installer,
  `release_build.xml`) with TIBCO's packaging tools.
- Signing, marketplace and a contribution registry.
- Legacy PDK project import.
- Fuller schema-import parity: attributes as fields, `xs:choice`, remote
  (http) schema imports, and a headless-engine run over a palette whose
  schemas are imported (basic XSD/WSDL import via
  `inputSchema`/`outputSchema`/`faultSchema` is done; see DESCRIPTOR.md).
- Wire the existing AppNode/Maven engine discovery hooks into the CLI; a
  smaller AppNode-derived bundle set remains a design goal.
