#!/usr/bin/env bash
# Capture real Studio screenshots for the docs pages.
#
# Reads docs-captures.txt: `run|TestClass|Workspace|Config` entries execute the
# SWTBot test with UITEST_CAPTURE=true (one Studio at a time, via run.sh's
# shared lock) and stage every captured PNG in doc-shots/; `asset|file|name`
# entries copy a staged PNG into docs/assets/ when run with --publish.
#
# Usage: tools/qa-studio-ui-macos/capture-docs.sh [--publish]
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DIR/../.." && pwd)"
cd "$ROOT"
PUBLISH=0
[[ "${1:-}" == "--publish" ]] && PUBLISH=1
STAGE="$DIR/doc-shots"
MAN="$DIR/docs-captures.txt"
mkdir -p "$STAGE" "$ROOT/docs/assets"

while IFS='|' read -r kind a b c; do
  [[ -z "$kind" ]] && continue
  [[ "$kind" == \#* ]] && continue
  case "$kind" in
    run)
      NAME="$(echo "$a" | sed 's/.*\.//')"
      LOG="$STAGE/run-$NAME.log"
      echo "== run $a ${b##*/} ${c:+(${c##*/})}"
      UITEST_CAPTURE=true "$DIR/run.sh" "$a" "$b" ${c:+"$c"} > "$LOG" 2>&1
      STATUS=$?
      grep -E '^\[ui-test\] (PASS|FAIL)' "$LOG" | tail -3
      [[ $STATUS -ne 0 ]] && echo "   run failed (exit $STATUS); see $LOG"
      REPORT=$(sed -n 's/^\[ui-test\] report: //p' "$LOG" | head -1)
      if [[ -n "$REPORT" ]] && compgen -G "$REPORT/doc-shots/*.png" > /dev/null; then
        cp "$REPORT"/doc-shots/*.png "$STAGE"/
      else
        echo "   (no captures)"
      fi
      ;;
    asset)
      if [[ $PUBLISH -eq 1 ]]; then
        cp -v "$STAGE/$a" "$ROOT/docs/assets/$b"
      else
        echo "asset $a -> docs/assets/$b (use --publish to copy)"
      fi
      ;;
  esac
done < "$MAN"
