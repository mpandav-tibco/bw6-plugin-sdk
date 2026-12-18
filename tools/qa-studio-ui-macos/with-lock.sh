#!/usr/bin/env bash
# Run any command that touches the shared Studio installation under the same
# lock that run.sh uses, so palette build/install steps and Studio runs never
# overlap across concurrent agents.
#
# Usage: tools/qa-studio-ui-macos/with-lock.sh <command> [args...]
set -euo pipefail

[[ $# -gt 0 ]] || { echo "usage: $0 <command> [args...]" >&2; exit 2; }

LOCK="${TMPDIR:-/tmp}/studio-ui-tests.lock"
for _ in $(seq 1 1800); do
  if mkdir "$LOCK" 2>/dev/null; then
    echo $$ > "$LOCK/pid"
    trap 'rm -rf "$LOCK"' EXIT
    export UI_TEST_LOCK_HELD=1
    exec "$@"
  fi
  OWNER="$(cat "$LOCK/pid" 2>/dev/null || true)"
  if [[ -n "$OWNER" ]] && ! kill -0 "$OWNER" 2>/dev/null; then
    echo "[lock] removing stale lock (pid $OWNER)" >&2
    rm -rf "$LOCK"
    continue
  fi
  echo "[lock] waiting for Studio lock (pid ${OWNER:-?})" >&2
  sleep 2
done
echo "[lock] timed out waiting for the Studio lock" >&2
exit 1
