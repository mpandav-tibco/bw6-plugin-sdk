#!/usr/bin/env bash
# Compiles the PaletteKit JUnit 5 extension against the jars shipped with BW.
set -euo pipefail

BW_HOME="${BW_HOME:-/Users/milindpandav/tibco_home/bw6/6.12}"
JDK="${BW_HOME}/tibcojre64/17/Contents/Home/bin/javac"
[ -x "$JDK" ] || JDK="$(command -v javac)"

CP=""
for pattern in 'junit-jupiter-api_*.jar' 'junit-jupiter-engine_*.jar' \
               'junit-platform-commons_*.jar' 'junit-platform-engine_*.jar' \
               'junit-platform-launcher_*.jar' 'opentest4j*.jar' 'org.apiguardian*.jar'; do
  jar="$(find "${BW_HOME}" -name "$pattern" -print -quit)"
  [ -n "$jar" ] && CP="${CP:+${CP}:}${jar}"
done

[ -n "$CP" ] || { echo "JUnit 5 jars not found under ${BW_HOME}" >&2; exit 1; }

rm -rf out out-test
mkdir -p out out-test
"$JDK" -cp "$CP" -d out $(find src/main -name '*.java')
"$JDK" -cp "$CP:out" -d out-test $(find src/test -name '*.java')

cat <<EOF
Built extension into $(pwd)/out (tests: $(pwd)/out-test)

Run the example test with:
  java -cp "$CP:out:out-test" \\
    -Dpalettekit.bin=$(cd ../.. && pwd)/bin/palettekit \\
    -Dbw.home=<TIBCO_HOME> -Dbw.workspace=<studio workspace> \\
    -Dbw.apps=<module>,<application> -Dbw.suite=<suite XML> \\
    com.acme.palettekit.junit.RunTests
EOF
