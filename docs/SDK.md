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

Shared resources are supported by **every activity kind** (`starter`, `signalin`, `sync`, `async`). They add design/model/runtime bundles and an SCR component that the activity can inject with `@Property`. Multiple shared resources per palette are supported.

The generated artifact layout (bundles, features, per-activity classes, XSDs, SCR descriptors) and the one-model/one-runtime-bundle strategy are in [ARCHITECTURE.md](ARCHITECTURE.md#generated-projects). The user-owned runtime class per activity is `<Activity>SynchronousActivity`, `<Activity>AsynchronousActivity` or `<Activity>EventSource` (starter/signalin).

## Dynamic schema mode

Dynamic activities add Input/Output Editor tabs backed by QName `EAttribute`s and the compiled editor schema. The full recipe - `AbstractInputEditorSection`, `SimpleSchemaTreeField`, `XSDUtility.createSchema`, explicit select/add/remove actions and signature resolution through `ModelHelper.getXSDElementByQName` - is in [LESSONS.md](LESSONS.md).

## Runtime SPI

| kind | class | required methods |
|---|---|---|
| sync | `SyncActivity<N>` | `execute(N, ProcessContext<N>)` |
| async | `AsyncActivity<N>` | `execute(N, ProcessContext<N>, AsyncActivityController)`, `postExecute(Serializable, ProcessContext<N>)`, `cancel(ProcessContext<N>)` |
| starter / signalin | `EventSource<N>` | `init(EventSourceKind)`, `start`, `stop`, `destroy`, `isStarted` |

Shared resource fields are injected with `@Property` on the activity class.

## Tooling

**Decision: a standalone, headless core first, with an optional thin Eclipse integration later.** The SDK must run in CI, on runtime-only hosts and in containers without Studio; codegen, compilation and packaging do not need Eclipse. A future Eclipse plugin would be a UX layer (hot reload, palette preview, launch-config refresh) over the same core.

The core is in **Python** because it is a build-time code generator: YAML/XML/zip/path libraries are readily available, there is no compile step and the generator is easy to review. Java is used only where BW provides the tooling (javac, the p2 publisher/director and Ant launch-target refresh).

## Phases

| Phase | Scope | Status |
|---|---|---|
| 0-5 | sync activity and install pipeline -> descriptor-driven SDK: structured schema, dynamic editors, multi-activity codegen, shared-resource codegen and injection | done |
| 6 | starter/async multi-activity Studio run matrix | engine run verified; in-Studio process-execution matrix pending |
| 7-8 | Advanced tab, EMF model Java, JUnit 5 design-time and engine test extension | done |
| 9 | `palettekit dev` | partial: watch/rebuild loop done, engine-backed run/hot reload not wired |
| 10-13 | browser designer UI, typed async/starter logic, PDK parity (Signal-In, controls, custom tabs, docs, packaging, unit tests), descriptor inheritance | done |

The authoritative capability and platform limits are in [support-matrix.md](support-matrix.md); engine-specific risks are in [ENGINE.md](ENGINE.md#known-risks). Open work is in the roadmap below.

## Roadmap

Open work, not yet scheduled:

- In-Studio process-execution matrix for multi-activity starter/async/Signal-In palettes (the headless engine and BW compilation already cover them; activity pages and widgets are covered by the SWTBot sweep, see [support-matrix.md](support-matrix.md)).
- Engine-backed `palettekit dev` (hot reload).
- Signing, marketplace and a contribution registry.
- Legacy PDK project import.
- Wire the existing AppNode/Maven engine discovery hooks into the CLI; a smaller AppNode-derived bundle set remains a design goal.
