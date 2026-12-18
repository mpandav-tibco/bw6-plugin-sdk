#!/usr/bin/env bash
# Regenerate the terminal transcripts the docs site includes from real runs.
#
# Every file under docs/snippets/ is captured verbatim from this repository's
# palettekit (commands prefixed with "$ " for readability). Re-run this script
# instead of editing the snippets by hand so the docs never drift from the tool.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/.." && pwd)"
OUT="$ROOT/docs/snippets"
PK="$ROOT/bin/palettekit"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/docs-snippets.XXXXXX")"
# macOS /var is a symlink to /private/var; palettekit prints the real path.
TMP_REAL="$(cd "$TMP" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$OUT"

# --- quick start: init, validate, generate --------------------------------
(
  cd "$TMP"
  mkdir qs && cd qs
  {
    echo '$ palettekit init my-tools --name MyTools --package com.acme.bw.mytools'
    "$PK" init my-tools --name MyTools --package com.acme.bw.mytools 2>&1
  } > "$OUT/init.txt"
  cd my-tools
  {
    echo '$ palettekit validate -d palette.yaml'
    "$PK" validate -d palette.yaml 2>&1
    echo '$ palettekit generate -d palette.yaml -o build'
    "$PK" generate -d palette.yaml -o build 2>&1
  } > "$OUT/quickstart.txt"
)

# --- plan: what a descriptor generates ------------------------------------
{
  echo '$ palettekit plan -d examples/starter-only/palette.yaml'
  "$PK" plan -d examples/starter-only/palette.yaml 2>&1
} > "$OUT/plan-starter-only.txt"

# --- tutorial: the Greet descriptor, validated and generated --------------
(
  cd "$TMP"
  mkdir tut && cd tut
  cat > palette.yaml <<'YAML'
palette:
  name: MyTools
  displayName: My Tools
  package: com.acme.bw.mytools
  namespace: http://ns.example.com/bw/palette/mytools
  version: 1.0.0
  provider: Example Corp

activities:
  - name: Greet
    description: Builds a greeting for a name.
    kind: sync
    schema: inline
    property:
      name: salutation
      label: Salutation
      default: Hello
    input:
      - { name: name, type: string }
    output:
      - { name: message, type: string }
    fault:
      - { name: reason, type: string }
YAML
  {
    echo '$ palettekit validate -d palette.yaml'
    "$PK" validate -d palette.yaml 2>&1
    echo '$ palettekit generate -d palette.yaml -o build'
    # Make the temp-dir prefix relative so the transcript stays meaningful.
    "$PK" generate -d palette.yaml -o build 2>&1 | sed "s|$TMP_REAL/tut/||"
  } > "$OUT/tutorial-validate-generate.txt"
)

# --- troubleshooting: real error transcripts -----------------------------
(
  cd "$TMP"
  mkdir err && cd err
  printf 'palette:\n  name: Broken\nactivities:\n  - name: X\n    kind: nope\n' > bad.yaml
  {
    echo '$ palettekit validate -d bad.yaml'
    "$PK" validate -d bad.yaml 2>&1 || true
  } > "$OUT/error-invalid-descriptor.txt"
)

cd "$ROOT"
{
  echo '$ palettekit build -d examples/starter-only/palette.yaml -o build'
  BW_HOME= "$PK" build -d examples/starter-only/palette.yaml -o "$TMP/out" 2>&1 || true
} > "$OUT/error-bw-home.txt"

echo "wrote:"
ls -1 "$OUT"
