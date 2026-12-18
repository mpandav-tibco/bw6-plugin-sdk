#!/usr/bin/env bash
# Run the Studio UI sweep cases serially (one Studio at a time via run.sh lock).
# Prereqs: palettes installed in the local BW/Studio home and demo workspaces
# generated (see AGENT-BRIEF.md). This script only runs UI tests; it does not
# build/install palettes or generate workspaces.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/../.." && pwd)"
cd "$ROOT"

run() { echo "== $* =="; "$DIR/run.sh" "$@"; }

# Dedicated + generic sweep per example (order matches QUEUE.md).
run com.acme.bw.uishowcase.uitest.PropertyRulesUiTest examples/property-rules/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/property-rules/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/property-rules.txt

run com.acme.bw.uishowcase.uitest.CustomTabUiTest examples/custom-tab/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/custom-tab/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/custom-tab.txt

run com.acme.bw.uishowcase.uitest.DemoToolsUiTest examples/demo-tools/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/demo-tools/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/demo-tools.txt

run com.acme.bw.uishowcase.uitest.InheritanceUiTest examples/inheritance/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/inheritance/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/inheritance.txt

run com.acme.bw.uishowcase.uitest.MultiSrDemoUiTest examples/multi-sr-demo/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/multi-sr-demo/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/multi-sr-demo.txt

run com.acme.bw.uishowcase.uitest.GraphQLConnectorUiTest examples/graphql-connector/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/graphql-connector/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/graphql-connector.txt

run com.acme.bw.uishowcase.uitest.SdkPaletteUiTest examples/sdk-palette/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/sdk-palette/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/sdk-palette.txt

run com.acme.bw.uishowcase.uitest.MultiToolsUiTest examples/multi-tools/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/multi-tools/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/multi-tools.txt

run com.acme.bw.uishowcase.uitest.MultiFileDescriptorUiTest examples/multifile-descriptor/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/multifile-descriptor/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/multifile-descriptor.txt

run com.acme.bw.uishowcase.uitest.SchemaImportUiTest examples/schema-import/build/bwdesign-workspace

run com.acme.bw.uishowcase.uitest.DynamicSchemaUiTest examples/dynamic-schema/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/dynamic-schema/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/dynamic-schema.txt

run com.acme.bw.uishowcase.uitest.StarterOnlyUiTest examples/starter-only/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/starter-only/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/starter-only.txt

run com.acme.bw.uishowcase.uitest.AsyncActivityUiTest examples/async-activity/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/async-activity/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/async-activity.txt

run com.acme.bw.uishowcase.uitest.SignalinActivityUiTest examples/signalin-activity/build/bwdesign-workspace
run com.acme.bw.uishowcase.uitest.ExampleUiTest examples/signalin-activity/build/bwdesign-workspace tools/qa-studio-ui-macos/configs/signalin-activity.txt

run com.acme.bw.uishowcase.uitest.SrPacksUiTest tools/qa-studio-ui-macos/fixtures/sr-packs-all/build/bwdesign-workspace

run com.acme.bw.uishowcase.uitest.ShowcaseClientUiTest examples/ui-showcase/build/ui-demo-ws
run com.acme.bw.uishowcase.uitest.RunShowcaseUiTest examples/ui-showcase/build/ui-demo-ws

echo "ALL UI TESTS PASSED"
