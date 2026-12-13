#!/usr/bin/env bash
set -euo pipefail

# On-prem/gated BW6 E2E smoke.
# Usage: BW_HOME=/path/to/tibcohome/bw6/6.x ./scripts/e2e_bw6.sh

BW_HOME="${BW_HOME:-}"
if [[ -z "$BW_HOME" ]]; then
  echo "BW_HOME is required" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m palettekit.cli validate -d examples/graphql-connector/palette.yaml
python3 -m palettekit.cli plan -d examples/graphql-connector/palette.yaml --json >/tmp/palettekit-plan.json
rm -rf /tmp/palettekit-graphql-build
python3 -m palettekit.cli build -d examples/graphql-connector/palette.yaml -o /tmp/palettekit-graphql-build --bw-home "$BW_HOME" --no-install
echo "E2E BW6 build smoke OK"
