# Writing activity logic

Where your own Java code lives, what PaletteKit generates around it, and what
survives a rebuild.

## The boundary

```
my-palette/
  palette.yaml                       what the activity is (fields, properties, UI)
  logic/
    PriceOrderSynchronousActivity.java   YOUR code - created once, never overwritten
  build/                             generated - safe to delete at any time
    workspace/.../runtime/
      PriceOrderInput.java           typed input        (regenerated every build)
      PriceOrderOutput.java          typed output       (regenerated every build)
      PriceOrderActivityBase.java    BW plumbing        (regenerated every build)
      PriceOrderSynchronousActivity.java   copy of logic/ with the package line fixed
```

`palette.yaml` and `logic/` are the only things you edit and commit. `build/` is
output. The first `generate`/`build` creates any missing file under `logic/` and
prints `[palettekit] created ...`; after that the file is yours.

## A `sync` activity

Implement one method:

```java
public class PriceOrderSynchronousActivity<N> extends PriceOrderActivityBase<N> {

    @Property
    public PriceOrder activityConfig;          // activity properties (General/Advanced tabs)

    @Override
    protected PriceOrderOutput execute(final PriceOrderInput input) throws Exception {
        PriceOrderOutput out = new PriceOrderOutput();
        out.setOrderId(input.getOrderId());
        out.setTotal(input.getItems().get(0).getUnitPrice());
        return out;
    }
}
```

You never touch XML. The generated base class decodes the BW input into
`PriceOrderInput`, calls `execute`, and encodes the returned `PriceOrderOutput`.
Any exception you throw becomes an activity fault carrying its message.

Keep the `@Property activityConfig` field in your class: the engine injects the
activity configuration into it. The class and file names are fixed by
PaletteKit (`<Activity>SynchronousActivity`).

### How `input` / `output` map to Java

| Descriptor | Java |
|---|---|
| `string`, `password`, `file`, `date`, `datetime`, `time`, `anyURI` | `String` |
| `int`/`integer`, `long`, `short`, `double`, `float`, `boolean` | `Integer`, `Long`, `Short`, `Double`, `Float`, `Boolean` |
| `decimal` | `BigDecimal` |
| `object` | nested `static final class` (`getOwner()` returns `Input.Owner`) |
| `array` of scalars | `List<T>`, never null (`getTags()`) |
| `array` with `fields` | `List<Nested>`, never null (`getItems()` returns `List<Input.Item>`) |

Everything is boxed so that an absent value is `null`. A field that is not
`optional` in the XSD may still arrive as `null` if the process leaves it
unmapped, so check the ones you depend on. On the output side a required field
that you leave unset raises a fault naming the field, instead of producing XML
that fails schema validation later.

Any field name works, including Java keywords and type names (`default`, `class`,
`String`): the getters and setters are always `getX` / `setX`, with one exception
- a field called `class` has the getter `getClass_()`, because `Object.getClass()`
is final.

### Changing the schema

Edit `input:` / `output:` in `palette.yaml` and rebuild. The typed classes
change, your file does not, and the compiler lists exactly the lines of your
logic that no longer match. Nothing is silently dropped.

## Dynamic schema activities

For an activity with `schema: dynamic`, the descriptor `input:` / `output:`
fields give the **default** typed shape: the generated Input/Output classes
describe an instance where no other element was picked in the editors. When
the user selects another element in the Input/Output Editor, that selection
is stored in the activity model and is available at runtime through
`activityConfig.getInputElementQName()` and
`activityConfig.getOutputElementQName()` (both `javax.xml.namespace.QName`;
`null` means the descriptor default). The generated stub lists both getters
for dynamic activities. The generated base class does not reshape the output
for you, so `execute` must branch on the QName and honour a custom element
itself:

```java
protected PriceOrderOutput execute(final PriceOrderInput input) throws Exception {
    final PriceOrderOutput output = new PriceOrderOutput();
    final QName selected = activityConfig.getOutputElementQName();
    if (selected != null && "CustomOutput".equals(selected.getLocalPart())) {
        output.setTotal(input.getItems().get(0).getUnitPrice());
    } else {
        output.setOrderId(input.getOrderId());
    }
    return output;
}
```

Check `getInputElementQName()` the same way when the input element itself
was customised.

## Using a shared resource

An activity that declares `resource: <Name>` gets the resource injected by BW.
The generated stub already contains the field:

```java
@Property(name = "GraphqlClient")          // the activity property, first letter upper-cased
public GraphQLClientResource graphqlClient;
```

It is the object your resource factory registered, with a getter per resource
field (passwords are already decrypted). Every activity has its own runtime
bundle, so `static` fields are not shared between activities; use
`resource.getSharedState()` (a `ConcurrentMap`) for an HTTP client, a token cache
or anything else all activities of the same resource instance should share.

## Faults with data

If the descriptor declares `fault:` fields, the generated code includes
`<Activity>FaultException` and a write-only `<Activity>Fault` bean. Throw the
exception from `execute` and the process sees the fault with that data (readable
in the error branch as `$_error_<Activity>//<field>`):

```java
final XFault data = new XFault();
data.setErrorCode("HTTP_ERROR");
throw new XFaultException("HTTP_ERROR", "The endpoint answered HTTP 401", data);
```

Any other exception still becomes a plain fault carrying its message.

## An `async` activity

Implement one method, `start`, and complete the job it is given:

```java
public class PriceOrderAsynchronousActivity<N> extends PriceOrderActivityBase<N> {

    @Property
    public PriceOrder activityConfig;

    @Override
    protected void start(final PriceOrderInput input, final PriceOrderJob job) throws Exception {
        final PriceOrderOutput output = new PriceOrderOutput();
        output.setOrderId(input.getOrderId());
        job.complete(output);
    }
}
```

The generated base class decodes the input, creates a `<Activity>Job` handle,
and calls `start`. Completing the job is the activity's one exit, exactly once:

- `job.complete(output)` — store the typed output and signal the engine
  (`controller.setDone(jobId)`; see below for the parked form).
- `job.fail(exception)`, `job.fail(code, message)` — store a failure; the
  engine is signalled the same way and `postExecute` raises it as an activity
  fault. Throwing from `start` is the same as `job.fail(exception)`. A typed
  `<Activity>FaultException` thrown or passed to `job.fail` keeps its fault
  data, exactly as for `sync` (see "Faults with data").
- If the work finishes after `start` returns, call
  `job.setPending(timeoutMs)` before returning; afterwards `complete`/`fail`
  signal through BW's `AsyncActivityCompletionNotifier.setReady(jobId)`
  instead of the controller, so they are safe to call from the finishing
  thread. If `start` returns having neither completed nor parked the job, the
  job is failed with a message saying so, instead of leaving the process
  suspended.

`postExecute` removes the stored outcome and encodes it exactly like the sync
base (or throws the stored failure). Override the no-op `onCancel()` when
cancellation should stop calls or threads you started. `cancel` only marks
the cancelled job (identified through the `ProcessContext` registered in
`execute`): because one activity instance serves every running process
instance, it never drops other jobs' stored outcomes, and a late completion
for the cancelled job is ignored rather than stored. The
`@Property activityConfig` field and the shared-resource field work exactly
as for `sync`.

## A `starter` activity (event source)

A starter has no input; its typed `<Activity>Output` bean is the event
payload. Implement `onStart` and call `emit(output)` for every event:

```java
public class PriceFeedEventSource<N> extends PriceFeedActivityBase<N> {

    @Property
    public PriceFeed activityConfig;

    @Override
    protected void onStart() throws ActivityLifecycleFault {
        final PriceFeedOutput event = new PriceFeedOutput();
        event.setSymbol("ACME");
        emit(event);   // encodes the bean and raises it with newEvent(...)
    }
}
```

The generated base owns the BW lifecycle — `init`, `start`, `stop`, `destroy`
and `isStarted` are final — and delegates to hooks: `onStart` is the one you
implement, `onInit(kind)`, `onStop()` and `onDestroy()` are no-op hooks to
override when the trigger needs setup or teardown. Poll `isStarted()` while
producing events in a loop. `emit` throws `IllegalStateException` when a
required output field is unset. Declared `fault:` fields generate no bean for
a starter: an event source has no activity-fault channel (problems belong in
the log, or thrown as `ActivityLifecycleFault` from a lifecycle hook).

## Migrating a raw-API async/starter class

The generated base class is additive and its name never collides with yours.
A class written earlier against the BW runtime API (`extends AsyncActivity` /
`extends EventSource`, calling `controller.setDone` / `newEvent` itself) keeps
compiling untouched — it simply does not extend the base, and the generated
beans/base sit unused beside it. To adopt the typed contract, delete the file
under `logic/` and rebuild: PaletteKit creates the new stub, and you move your
work into `start(input, job)` / `onStart()` + `emit(...)`.

## Helper classes

Any other `.java` file under `logic/` is a helper and is copied into the runtime
bundle, so `logic/PriceCalculator.java` or `logic/util/Dates.java` can be called
from your activity class. The `package` line is set for you (a file in
`logic/util/` lands in the `util` sub-package; a file without a package line gets
one). Rules:

- File names ending in `SynchronousActivity`, `AsynchronousActivity` or
  `EventSource` are reserved for the activity classes.
- A multi-activity palette builds one runtime bundle per activity and copies every
  helper into each, so keep helpers independent of one activity's generated
  `<Activity>Input` / `<Activity>Output` types.
- Third-party jars are not handled; helpers can use the JDK and the BW runtime API.

## Renaming, moving and regenerating

- The `package` line, the import of the activity's configuration class and the
  `<PALETTE>Constants` name in your file are rewritten in the build copy, so
  renaming the palette or its package does not break the build; you never have to
  edit them.
- If you rename an activity, rename its file in `logic/` to match; otherwise
  PaletteKit creates a fresh stub for the new name and the old file is ignored.
- Delete a file in `logic/` to get a fresh stub on the next build.
- `palettekit dev` watches `logic/` and rebuilds when you save.

## Not covered

- The SDK ships no connector-specific runtime code. Protocol and product
  behaviour (GraphQL, REST, Kafka, ...) belongs in the connector's own `logic/`
  folder, as `examples/graphql-connector` does (see [SDK validation](SDK-VALIDATION.md)).
- Descriptors that are not loaded from a file (embedded use of the Python API)
  have no `logic/` folder; the stub is rendered into the build only.
