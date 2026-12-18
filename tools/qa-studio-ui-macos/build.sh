#!/usr/bin/env bash
# Build the Studio UI test bundle and deploy it into Studio's plugins dir.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

# Compiling and replacing the deployed bundle is a shared-resource mutation:
# serialize it with Studio runs and with other agents' builds.
if [[ "${UI_TEST_LOCK_HELD:-}" != "1" ]]; then
  exec "$HERE/with-lock.sh" "$0" "$@"
fi

BW_HOME="${BW_HOME:?set BW_HOME to a BW 6.12 install}"
STUDIO="$BW_HOME/studio/4.0"
POOL="$BW_HOME/eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.touchpoint.eclipse/plugins"
CP="$POOL/org.eclipse.swtbot.swt.finder_4.3.0.202506021445.jar:$POOL/org.eclipse.swtbot.eclipse.finder_4.3.0.202506021445.jar:$POOL/org.eclipse.swtbot.eclipse.core_4.3.0.202506021445.jar:$POOL/org.eclipse.swtbot.junit4_x_4.3.0.202506021445.jar:$POOL/org.junit_4.13.2.v20230809-1000.jar:$POOL/org.hamcrest_2.2.0.v20210711-0821.jar:$POOL/org.hamcrest.core_2.2.0.v20230809-1000.jar:$POOL/org.hamcrest.library_2.2.0.v20230809-1000.jar:$POOL/org.eclipse.swt.cocoa.macosx.aarch64_3.124.200.v20231113-1355:$POOL/org.eclipse.jface_3.32.0.v20231107-0834.jar:$POOL/org.eclipse.ui_3.205.0.v20230922-1312.jar:$POOL/org.eclipse.ui.ide_3.22.0.v20231102-1012.jar:$POOL/org.eclipse.ui.workbench_3.131.0.v20231201-0512.jar:$POOL/org.eclipse.core.runtime_3.30.0.v20231102-0719.jar:$POOL/org.eclipse.core.resources_3.20.0.v20231102-0934.jar:$POOL/org.eclipse.core.jobs_3.15.100.v20230930-1207.jar:$POOL/org.eclipse.equinox.common_3.18.200.v20231106-1826.jar:$POOL/org.eclipse.osgi_3.18.600.v20231110-1900.jar"
JAVAC="$BW_HOME/tibcojre64/17/Contents/Home/bin/javac"
cd "$HERE"
rm -rf build/classes
mkdir -p build/classes
"$JAVAC" -source 17 -target 17 -d build/classes -cp "$CP" src/com/acme/bw/uishowcase/uitest/*.java
(cd build/classes && jar cfm ../com.acme.bw.uishowcase.uitest_1.0.0.jar ../../MANIFEST.MF com)
cp build/com.acme.bw.uishowcase.uitest_1.0.0.jar "$STUDIO/eclipse/plugins/"
echo "[ui-test] harness deployed to $STUDIO/eclipse/plugins"
