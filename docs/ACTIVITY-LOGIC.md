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

## `async` and `starter` activities

These are still a single class (there is no typed wrapper yet). PaletteKit
creates the skeleton (`<Activity>AsynchronousActivity` /
`<Activity>EventSource`) under `logic/` once and never overwrites it. You work
with the BW runtime API directly (`controller.setDone`, `postExecute`,
`eventSourceContext.newEvent`).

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

- Activities that still name a `runtimeTemplate` (the `graphql-query` example)
  keep their runtime class fully generated; connector-specific logic belongs in
  the connector, as `examples/graphql-connector` does (see [SDK validation](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/docs/SDK-VALIDATION.md)).
- Descriptors that are not loaded from a file (embedded use of the Python API)
  have no `logic/` folder; the stub is rendered into the build only.
