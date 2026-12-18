#!/usr/bin/env bash
# Run one Studio UI test class through SWTBot's JUnit 4 headless runner.
#
# Usage: tools/qa-studio-ui-macos/run.sh [TestClass] [WorkspaceTemplate] [ConfigFile]
#   TestClass          fully qualified test class (default: smoke test)
#   WorkspaceTemplate  existing workspace copied for the run; a fresh empty
#                      workspace is used when omitted
#   ConfigFile         optional activities config installed as
#                      <workspace>/.ui-test/activities.txt (ExampleUiTest)
#
# Requires: BW 6.12 Studio under $BW_HOME, the ui-showcase palette installed,
# and the compiled test bundle deployed to Studio's plugins directory.
set -euo pipefail

CLASS="${1:-com.acme.bw.uishowcase.uitest.ShowcaseUiTest}"
TEMPLATE="${2:-}"
CONFIG="${3:-}"
BW_HOME="${BW_HOME:?set BW_HOME to a BW 6.12 install}"
STUDIO="$BW_HOME/studio/4.0"
LAUNCHER="$STUDIO/MacOS/TIBCOBusinessStudio"
HARNESS_JAR="$STUDIO/eclipse/plugins/com.acme.bw.uishowcase.uitest_1.0.0.jar"

[[ -x "$LAUNCHER" ]] || { echo "Studio launcher not found: $LAUNCHER" >&2; exit 2; }
[[ -f "$HARNESS_JAR" ]] || { echo "Test bundle not deployed: $HARNESS_JAR" >&2; exit 2; }

# Only one Studio may run against this installation at a time: serialize runs
# (and palette installs use the same lock) so a concurrent subagent waits
# instead of corrupting the shared configuration area.
LOCK="${TMPDIR:-/tmp}/studio-ui-tests.lock"
for _ in $(seq 1 1800); do
  [[ "${UI_TEST_LOCK_HELD:-}" == "1" ]] && break
  if mkdir "$LOCK" 2>/dev/null; then
    echo $$ > "$LOCK/pid"
    trap 'rm -rf "$LOCK"' EXIT
    break
  fi
  OWNER="$(cat "$LOCK/pid" 2>/dev/null || true)"
  if [[ -n "$OWNER" ]] && ! kill -0 "$OWNER" 2>/dev/null; then
    echo "[ui-test] removing stale lock (pid $OWNER)" >&2
    rm -rf "$LOCK"
    continue
  fi
  echo "[ui-test] waiting for another Studio run (pid ${OWNER:-?})" >&2
  sleep 2
done

WORK="$(mktemp -d "${TMPDIR:-/tmp}/studio-ui-tests.XXXXXX")"
WS="$WORK/ws"
OUT="$WORK/report"
LOG="$WORK/studio.log"
mkdir -p "$WS" "$OUT"
# Docs screenshot captures (UITEST_CAPTURE=true) land here, next to the
# periodic screen shots, so each run's artifacts stay together.
export UITEST_SHOTS_DIR="${UITEST_SHOTS_DIR:-$OUT/doc-shots}"

if [[ -n "$TEMPLATE" ]]; then
  [[ -d "$TEMPLATE" ]] || { echo "Workspace template not found: $TEMPLATE" >&2; exit 2; }
  cp -R "$TEMPLATE/." "$WS/"
  rm -f "$WS/.metadata/.lock"
fi

if [[ -n "$CONFIG" ]]; then
  [[ -f "$CONFIG" ]] || { echo "Config file not found: $CONFIG" >&2; exit 2; }
  mkdir -p "$WS/.ui-test"
  cp "$CONFIG" "$WS/.ui-test/activities.txt"
fi

echo "[ui-test] class: $CLASS"
echo "[ui-test] workspace: $WS"
echo "[ui-test] report: $OUT"
echo "[ui-test] log: $LOG"

"$LAUNCHER" -nosplash -consoleLog -clean -data "$WS" \
  -application org.eclipse.swtbot.eclipse.junit.headless.swtbottestapplication \
  -testApplication org.eclipse.ui.ide.workbench \
  -classname "$CLASS" -testPluginName com.acme.bw.uishowcase.uitest \
  formatter=org.apache.tools.ant.taskdefs.optional.junit.PlainJUnitResultFormatter \
  formatter=org.apache.tools.ant.taskdefs.optional.junit.XMLJUnitResultFormatter,"$OUT/TEST-$CLASS.xml" \
  > "$LOG" 2>&1 &
PID=$!

# The harness halts the JVM itself once the workbench closes; this loop is the
# outer safety net for failures that happen before the test class starts. It
# also captures a screenshot every ~15s so a failed UI state can be inspected.
SHOTS="$OUT/shots"
mkdir -p "$SHOTS"
shot=0
for i in $(seq 1 600); do
  kill -0 "$PID" 2>/dev/null || break
  if [ $((i % 15)) -eq 1 ]; then
    screencapture -x "$SHOTS/$(printf '%03d' "$shot").png" 2>/dev/null || true
    shot=$((shot + 1))
  fi
  sleep 1
done
echo "[ui-test] screenshots: $SHOTS ($shot captured)"
if kill -0 "$PID" 2>/dev/null; then
  echo "[ui-test] timed out after 10 minutes, killing $PID" >&2
  kill -9 "$PID" 2>/dev/null || true
fi
wait "$PID" 2>/dev/null || true

REPORT="$OUT/TEST-$CLASS.xml"
if [[ ! -s "$REPORT" ]]; then
  echo "[ui-test] no report produced; see $LOG" >&2
  exit 1
fi
python3 - "$REPORT" <<'PY'
import sys
import xml.etree.ElementTree as ET

root = ET.parse(sys.argv[1]).getroot()
print("[ui-test] tests=%s failures=%s errors=%s time=%ss" % (
    root.get("tests"), root.get("failures"), root.get("errors"), root.get("time")))
failed = False
for case in root.iter("testcase"):
    problems = [child for child in case if child.tag in ("failure", "error")]
    print("[ui-test] %s %s" % ("FAIL" if problems else "PASS", case.get("name")))
    for problem in problems:
        message = (problem.get("message") or "").strip() or problem.tag
        for line in message.splitlines()[:40]:
            print("  " + line)
    failed = failed or bool(problems)
sys.exit(1 if failed else 0)
PY
