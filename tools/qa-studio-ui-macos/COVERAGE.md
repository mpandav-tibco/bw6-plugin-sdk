# Studio UI coverage matrix

Every UI item the descriptor can produce, the example that exercises it, and the
Studio test that proves it renders and behaves correctly in real Studio.

Status: `verified` = asserted by a passing SWTBot test in this repo.
`pending` = example exists, test not yet green. `gap` = no example exercises it.

## Activity editor — property controls

| UI item | Descriptor key | Example | Test | Status |
|---|---|---|---|---|
| text field | `properties[].type: string` | all | ExampleUiTest (all cases) | verified |
| password field (masked) | `type: password` | ui-showcase, property-rules | RunShowcaseUiTest, PropertyRulesUiTest | verified |
| integer / decimal field | `type: integer|decimal` | ui-showcase | RunShowcaseUiTest | verified |
| checkbox | `type: boolean` | ui-showcase | RunShowcaseUiTest | verified |
| radio group | `control: radio` + `enum` | ui-showcase | RunShowcaseUiTest | verified |
| combo / enum | `enum` | ui-showcase, property-rules | RunShowcaseUiTest, PropertyRulesUiTest | verified |
| enum labels via value map | `valueMap` | ui-showcase | ShowcaseClientUiTest | verified |
| file picker | `type: file` | ui-showcase | RunShowcaseUiTest | verified |
| directory picker | `type: directory` | ui-showcase | RunShowcaseUiTest | verified |
| date/time picker | `type: datetime` | ui-showcase | RunShowcaseUiTest | verified |
| key/value table | `control: keyvalue` | ui-showcase (SR) | ShowcaseClientUiTest | verified |
| typed table with add row | `control: table` + `columns` | ui-showcase | RunShowcaseUiTest | verified |
| table cell edit + persistence | `columns[].editor` | ui-showcase | RunShowcaseUiTest (add row) | partial - add row verified, edit/persist not asserted |
| tooltip | `tooltip` | ui-showcase, graphql-connector | ShowcaseClientUiTest, GraphQLConnectorUiTest | verified |
| read-only field | `readOnly` | ui-showcase | ShowcaseClientUiTest | verified |
| hidden field | `hidden` | ui-showcase | ShowcaseClientUiTest | verified |
| placeholder text | `placeholder` | ui-showcase | ShowcaseClientUiTest | verified |
| validation (regex, min/max) | `validation` | ui-showcase, graphql-connector | ShowcaseClientUiTest | verified |
| required marker | `requiredWhen` | ui-showcase, property-rules | ShowcaseClientUiTest, PropertyRulesUiTest | verified |
| visibility rule | `visibleWhen` | ui-showcase, property-rules, multi-sr-demo, graphql-connector | ShowcaseClientUiTest, PropertyRulesUiTest | verified |
| enablement rule | `enabledWhen` | ui-showcase, property-rules | ShowcaseClientUiTest, PropertyRulesUiTest | verified |
| property ordering | `priority` | ui-showcase | - | pending (declared; render order not asserted) |
| module property marker | `moduleProperty` | graphql-connector, inheritance, multi-sr-demo, sdk-palette, ui-showcase | GraphQLConnectorUiTest, SdkPaletteUiTest, InheritanceUiTest, MultiSrDemoUiTest | verified |
| resource reference picker | `resource`, `resourceType` | graphql-connector, inheritance, multi-sr-demo, sdk-palette | GraphQLConnectorUiTest, InheritanceUiTest, MultiSrDemoUiTest, SdkPaletteUiTest | verified |
| resource viewer link | `resourceViewer` | graphql-connector, ui-showcase | - | pending (field renders; viewer action not asserted) |
| values from another field | `valuesFrom` | graphql-connector | GraphQLConnectorUiTest (combo+tooltip only) | partial - refresh NOT verified |
| property button handler | `control: button` | ui-showcase | RunShowcaseUiTest | verified |
| filtered activity reference | `control: activityReference` + `activityFilter` | ui-showcase | RunShowcaseUiTest | verified |

## Activity editor — structure

| UI item | Descriptor key | Example | Test | Status |
|---|---|---|---|---|
| property tab | `properties[].tab` | ui-showcase, property-rules, inheritance, ... | RunShowcaseUiTest | verified |
| collapsible group | `group` + `collapsed` | ui-showcase (SR) | ShowcaseClientUiTest | verified |
| custom tab | `customTabs` | custom-tab | CustomTabUiTest | verified |
| sync activity | `kind: sync` | property-rules, ui-showcase | RunShowcaseUiTest | verified |
| async activity | `kind: async` | async-activity | AsyncActivityUiTest | verified |
| signal-in activity | `kind: signalin` | signalin-activity | SignalinActivityUiTest | verified |
| starter activity | `kind: starter` | starter-only | StarterOnlyUiTest | verified |
| inherited activity | `extends`, `abstract` | inheritance | InheritanceUiTest | verified |
| multi-file descriptor | `ref` | multifile-descriptor | MultiFileDescriptorUiTest | verified |
| imported input XSD | `inputSchema` | schema-import | SchemaImportUiTest | verified |
| imported output/fault XSD/WSDL | `outputSchema`, `faultSchema` | schema-import | SchemaImportUiTest | verified |

## Shared resource editor

| UI item | Descriptor key | Example | Test | Status |
|---|---|---|---|---|
| section | `fields[].section` | ui-showcase, graphql-connector | ShowcaseClientUiTest | verified |
| custom section | `customSections` | ui-showcase | ShowcaseClientUiTest | verified |
| test connection button | `testConnection` | ui-showcase | ShowcaseClientUiTest | verified |
| TLS toggle hides SSL fields | `visibleWhen` | ui-showcase | ShowcaseClientUiTest | verified |
| SR packs (all 8 fragments) | `ref:` to examples/sr-packs fragments | fixture tools/qa-studio-ui-macos/fixtures/sr-packs-all (examples/sr-packs is not a palette) | SrPacksUiTest | verified |
| multiple SRs in one palette | several `sharedResources` | multi-sr-demo | MultiSrDemoUiTest | verified |
| SR inheritance | `extends` | inheritance | InheritanceUiTest | verified |

## Examples without a dedicated UI surface

`sdk-palette` (toolbar/palette entry points), `multi-tools` (multiple tools in one
plugin), `demo-tools` (demo app packaging), `dynamic-schema` (runtime schema),
`graphql-connector` (real-world connector: uses most property features at once).
These are covered by the generic `ExampleUiTest` label sweep.
