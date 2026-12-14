#!/usr/bin/env bash
# Compiles the PaletteKit JUnit 5 extension against the jars shipped with BW.
# Works on macOS, Linux and Git Bash on Windows.
#
#   BW_HOME=/path/to/tibco/bw6/6.13 ./build.sh
set -euo pipefail

BW_HOME="${BW_HOME:-}"
if [ -z "$BW_HOME" ] || [ ! -d "$BW_HOME" ]; then
  echo "Set BW_HOME to your BusinessWorks installation (the folder that contains tibcojre64)." >&2
  exit 1
fi

# Use the JDK that ships with BW when there is one, else javac from PATH.
JDK=""
for candidate in "${BW_HOME}/tibcojre64/17/bin/javac" "${BW_HOME}/tibcojre64/17/bin/javac.exe" \
                 "${BW_HOME}/tibcojre64/17/Contents/Home/bin/javac"; do
  if [ -x "$candidate" ]; then JDK="$candidate"; break; fi
done
[ -n "$JDK" ] || JDK="$(command -v javac)"

# Native Windows Java wants ';' between classpath entries and drive-letter paths.
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) SEP=';' ;;
  *) SEP=':' ;;
esac
native() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }

CP=""
for pattern in 'junit-jupiter-api_*.jar' 'junit-jupiter-engine_*.jar' \
               'junit-platform-commons_*.jar' 'junit-platform-engine_*.jar' \
               'junit-platform-launcher_*.jar' 'org.opentest4j_*.jar' 'opentest4j*.jar' \
               'org.apiguardian*.jar'; do
  jar="$(find "${BW_HOME}" -name "$pattern" -print -quit 2>/dev/null)"
  [ -n "$jar" ] && CP="${CP:+${CP}${SEP}}$(native "$jar")"
done

[ -n "$CP" ] || { echo "JUnit 5 jars not found under ${BW_HOME}" >&2; exit 1; }

rm -rf out out-test
mkdir -p out out-test
"$JDK" -encoding UTF-8 -cp "$CP" -d out $(find src/main -name '*.java')
"$JDK" -encoding UTF-8 -cp "$CP${SEP}out" -d out-test $(find src/test -name '*.java')

REPO="$(cd ../.. && pwd)"
if [ "$SEP" = ';' ]; then LAUNCHER="$(native "$REPO")/bin/palettekit.cmd"; else LAUNCHER="${REPO}/bin/palettekit"; fi

cat <<EOF2
Built extension into $(pwd)/out (tests: $(pwd)/out-test)

Run the unit tests of the extension itself (no BW engine needed) with:
  java -cp "$CP${SEP}out${SEP}out-test" com.acme.palettekit.junit.RunTests com.acme.palettekit.junit.BWEngineExtensionTest

Run an engine test with:
  java -cp "$CP${SEP}out${SEP}out-test" \\
    -Dpalettekit.bin=${LAUNCHER} \\
    -Dbw.home=<TIBCO_HOME> -Dbw.apps=<module>,<application> \\
    -Dbw.suite=<suite XML> com.acme.palettekit.junit.RunTests <test class>
EOF2
