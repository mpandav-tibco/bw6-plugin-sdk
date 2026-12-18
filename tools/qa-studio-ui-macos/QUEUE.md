# Studio UI validation queue

Serial queue for the orchestrated Studio UI exercise. One case at a time:
a subagent owns a case until it passes (or reports a hard blocker), then the
orchestrator starts the next.

Status values: `pending`, `in-progress`, `pass`, `blocked`, `skipped`.

| # | Case | Studio test | Workspace | Config | Status |
|---|---|---|---|---|---|
| 1 | property-rules | PropertyRulesUiTest | examples/property-rules/build/bwdesign-workspace | configs/property-rules.txt | pass |
| 2 | custom-tab | ExampleUiTest + CustomTabUiTest | examples/custom-tab/build/bwdesign-workspace | configs/custom-tab.txt | pass |
| 3 | demo-tools | ExampleUiTest + DemoToolsUiTest | examples/demo-tools/build/bwdesign-workspace | configs/demo-tools.txt | pass |
| 4 | inheritance | ExampleUiTest + InheritanceUiTest | examples/inheritance/build/bwdesign-workspace | configs/inheritance.txt | pass |
| 5 | multi-sr-demo | ExampleUiTest + MultiSrDemoUiTest | examples/multi-sr-demo/build/bwdesign-workspace | configs/multi-sr-demo.txt | pass |
| 6 | graphql-connector | ExampleUiTest + GraphQLConnectorUiTest (valuesFrom refresh verified) | examples/graphql-connector/build/bwdesign-workspace | configs/graphql-connector.txt | pass |
| 7 | sdk-palette | ExampleUiTest + SdkPaletteUiTest | examples/sdk-palette/build/bwdesign-workspace | configs/sdk-palette.txt | pass |
| 8 | multi-tools | ExampleUiTest + MultiToolsUiTest | examples/multi-tools/build/bwdesign-workspace | configs/multi-tools.txt | pass |
| 9 | multifile-descriptor | ExampleUiTest + MultiFileDescriptorUiTest | examples/multifile-descriptor/build/bwdesign-workspace | configs/multifile-descriptor.txt | pass |
| 10 | schema-import | SchemaImportUiTest (no properties; generic sweep N/A) | examples/schema-import/build/bwdesign-workspace | - | pass |
| 11 | dynamic-schema | ExampleUiTest + DynamicSchemaUiTest | examples/dynamic-schema/build/bwdesign-workspace | configs/dynamic-schema.txt | pass |
| 12 | starter-only | ExampleUiTest + StarterOnlyUiTest | examples/starter-only/build/bwdesign-workspace | configs/starter-only.txt | pass |
| 13 | async-activity | ExampleUiTest + AsyncActivityUiTest | examples/async-activity/build/bwdesign-workspace | configs/async-activity.txt | pass |
| 14 | signalin-activity | ExampleUiTest + SignalinActivityUiTest | examples/signalin-activity/build/bwdesign-workspace | configs/signalin-activity.txt | pass |
| 15 | sr-packs | SrPacksUiTest (fixture palette tools/qa-studio-ui-macos/fixtures/sr-packs-all refs all 8 fragments; examples/sr-packs has no palette.yaml, generic sweep N/A) | tools/qa-studio-ui-macos/fixtures/sr-packs-all/build/bwdesign-workspace | - | pass |
| 16 | ui-showcase (SR editor) | ShowcaseClientUiTest | examples/ui-showcase/build/ui-demo-ws | - | pass |
| 17 | ui-showcase (activity editor) | RunShowcaseUiTest | examples/ui-showcase/build/ui-demo-ws | - | pass |

## Per-case definition of done

- `palettekit build` and `palettekit install` succeed for the example.
- A demo workspace exists (generated with `palettekit test --generate-demo`).
- The Studio UI test passes with no manual interaction.
- Any real generator/UI defect found is fixed in the generator, the example
  palette rebuilt/reinstalled, golden snapshots regenerated, and the test
  re-run green.
- Nothing is committed or pushed; docs stay uncommitted.
