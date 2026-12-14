# Lessons encoded in the prototype

Every issue found while building the first palette, and where it is handled now. Engine-specific debugging conclusions live in [ENGINE-HANDOFF.md](ENGINE-HANDOFF.md).

| # | Symptom | Root cause | Fix in prototype | Guard |
|---|---|---|---|---|
| 1 | Palette works in Studio but runtime bundles are never loaded | Palette dir had no `lib/bwextension.ini`; Studio does not treat it as a BW extension | `assemble()` writes the ini | `verify_palette()` |
| 2 | Launch configuration lacks the palette's runtime bundles | `runtime.target` / `BWApplication.launch` are baked into the Studio bundle at install time | `palettekit install` re-runs BW's `setup-bwthor-launch` Ant target | automatic on install |
| 3 | `No ComponentFactory found for activity type ...` | SCR factory PID did not match the ActivityManager filter `com.tibco.bw.palette.*` / `bw.palette.*` | factory PID uses `com.tibco.bw.palette.<palette>.<Activity>` | `verify_workspace()` |
| 4 | Runtime cannot load the activity configuration class | Model bundle was only in the design palette | model bundle/feature are copied to `runtime/` too | `verify_palette()` |
| 5 | `Duplicate definition of element {...}EchoOutput` | Activity XSD defined the element twice | XSD is generated from one descriptor definition | `verify_workspace()` duplicate check |
| 6 | Rebuild has no effect in Studio | p2 keys artifacts by version; `.qualifier` was stripped to the same `1.0.0` | timestamp qualifier + uninstall old version before install | automatic on build/install |
| 7 | `prefix cannot be "null" when creating a QName` | genxdm Txdm rejects `null` prefixes, even for unqualified elements | runtime template passes `""` | template code |
| 8 | `NullPointerException: ... "eAttributes" is null` during activity init | Process saved against an older model lost its `<value ...>` activity config | regenerate/re-import a fresh sample app | documented in `DEMO.md` |
| 9 | `Invalid conversion from string to int/decimal/boolean` | Studio mapping used literal text for typed XSD elements | sample app uses `xs:int()`, `xs:decimal()`, `xs:boolean()` | sample app |
| 10 | Design bundle compiles against an old model | Installed palette jar was earlier on the javac classpath | workspace bundles are placed first on the classpath | `build.py` compile order |
| 11 | EMF model annotations drift from the ecore | Generated model Java was adapted by substitution instead of regenerated | EMF codegen now generates the model Java from ecore/genmodel (`--no-emf-codegen` reuses the template) | build default |
| 12 | Interactive Studio testing is slow | UI-only workflow | `bwdesign` console (import, listActivityTypes, validate, export) | `docs/DEMO.md` |

## Automated by `palettekit build`

- no unresolved `@@PLACEHOLDER@@` or `.qualifier`
- no duplicate global XSD elements
- SCR factory PID matches the BW ActivityManager filter
- `ActivityTypeConfigEMF` namespace/class exist in the ecore
- runtime palette has model + runtime bundles
- `lib/bwextension.ini`, p2 features and design/runtime features exist

## Automated by `palettekit install`

- palette link file
- p2 uninstall of the previous version
- p2 install of the new version
- refresh of Studio's runtime target and launch configuration

## Dynamic Input/Output Editors (Parse JSON / Mapper pattern)

This is the recipe that finally worked in Studio:

1. **Store a QName, not an XSD object.** The activity model feature is an
   `EAttribute` of EMF type `QName` (`InputElementQName`,
   `OutputElementQName`), not an `EReference` to `XSDElementDeclaration`.
   A QName serializes as a plain value and resolves through
   `ModelHelper.getXSDElementByQName(activityConfig, qname)`.
2. **Use the editor base classes.** `AbstractInputEditorSection` /
   `AbstractOutputEditorSection` (both extend `AbstractInlineSchemaSection`)
   and register the section under
   `tibco.bw.activity.property.tab.inputEditor` / `...outputEditor`.
3. **`getContainerInput()` must be dynamic.** The tree must return
   `section.getInput()` on every call. Caching the value at tree creation
   returns `null` and the select dialog never opens.
4. **Compile the editor schema.** Build it with
   `XSDUtility.createSchema(namespace)` and run it through
   `BWExtensionActivitySchema.compileSchema(...)`. A raw
   `XSDFactory.createXSDSchema()` has no schema-for-schema and the tree fails
   with `getSchemaForSchema() is null`.
5. **Contribute the actions explicitly.** `createStandardActions(...)` must add
   `SimpleSchemaSelectElementAction` (with the `SchemaCreationStrategy`),
   add-element actions and `SimpleSchemaRemoveElementAction`. An empty
   override gives you a tree with no buttons.
6. **Signature resolves the selection.** `getInputType/getOutputType(config)`
   reads the QName from the EMF config object and returns the resolved element.
   For true dynamic behavior there must be no static fallback when the QName is
   empty.
7. **Never re-seed a fallback schema on refresh.** It makes removal impossible:
   the mapping comes straight back. The model feature is the source of truth.

Reference implementations in the product: Parse JSON (input + output editor),
Mapper (`AbstractInputEditorSection`, input only; the output reuses the input).

## Shared-resource design UI

These are the connector UI rules we learned the hard way:

1. **Bind the `SRAttributeBindingField`, not the underlying control.** Native
   sections call `getBindingManager().bind(bindingField, input, literal)`.
   Binding the inner `Text`/`Button` leaves the literal/module-property chooser
   without a model and makes it look dead or invisible.
2. **Always set `GridData` on the binding field.** Without layout data the
   chooser gets zero width: it is clickable but not painted.
3. **Pass the label** to `createSRAttributeBindingField(...)`; the 3-arg
   overload leaves the row without a label.
4. **Re-layout after visibility changes.** Setting `exclude` on `GridData` is
   not enough; call `parentComposite.layout(true, true)` after toggling.
5. **Hide the whole `PropertyField`** for conditional resource references, not
   only its viewer control, otherwise stray icons remain on the canvas.
6. **One resource type per concept.** Remove legacy shared-resource bundles
   from the Studio p2 profile - two registered types show up twice in the New
   menu even if only one is used.
7. Native HTTP connector sections are the best reference: they use
   `BWSRFieldFactory.createAttributeBinding*` helpers plus
   `createBWResourceReferenceViewer`, which gives the blue resource link.
8. Do not hand-build a `Text`/`Button` + `SRAttributeBindingField` cell. Use
   `createAttributeBindingText`, `...PasswordText`, `...Spinner` and
   `...CheckButton`; the helpers create the label, control and chooser with the
   correct layout. Hand-built cells look full-width at the section level but
   collapse the text to its preferred width.
9. Resource viewers need the exact QName **and** file extension used by the
   native palette. For identity that is
   `{...identity/subject}SubjectConfiguration` + `userIdResource`
   (capital `I`), not the `useridentity` package + `useridResource`.
10. Wrap a resource viewer in its own row composite spanning both columns.
    `getControl()` does not include the hyperlink, so hiding the viewer alone
    leaves the link visible; hiding the row hides the whole thing.
11. Bind the `SRAttributeBindingField` itself (`getBindingManager().bind(field,
    input, literal)`), never the inner control.
12. The section body is already full width (`GridLayout(2,false)`); when
    controls look narrow, the bug is inside the field cell, not in the section.
13. SWT `setEnabled` does **not** cascade from a composite to its children.
    Disabling a row leaves the inner text/combo/button enabled; walk the
    children recursively.
14. After changing visibility, lay out the **top-most** ancestor composite,
    not just the section body. The scrolled form only reflows (and dependent
    rows only appear) when the outer container is laid out - collapsing or
    expanding a section works for the same reason.

## Still manual / next

- Studio run matrix for multi-activity starter/async palettes (the headless engine already covers them)
- `palettekit dev` hot reload backed by the engine
- activity property controls beyond text/password/combo/checkbox/radio (shared-resource UI already has spinner, key/value table and file controls)
- cross-section visibility rules
- contribution registry and legacy PDK importer
