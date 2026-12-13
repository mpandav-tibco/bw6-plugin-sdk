#!/usr/bin/env bash
# Compiles the PaletteKit JUnit 5 extension against the jars shipped with BW.
set -euo pipefail

BW_HOME="${BW_HOME:-/Users/milindpandav/tibco_home/bw6/6.12}"
JDK="${BW_HOME}/tibcojre64/17/Contents/Home/bin/javac"
[ -x "$JDK" ] || JDK="$(command -v javac)"

CP=""
for pattern in 'junit-jupiter-api_*.jar' 'junit-platform-commons_*.jar' 'opentest4j_*.jar' 'org.apiguardian_*.jar'; do
  jar="$(find "${BW_HOME}" -name "$pattern" -print -quit)"
  [ -n "$jar" ] && CP="${CP:+${CP}:}${jar}"
done

[ -n "$CP" ] || { echo "JUnit 5 jars not found under ${BW_HOME}" >&2; exit 1; }

rm -rf out
mkdir -p out
"$JDK" -cp "$CP" -d out $(find src -name '*.java')

echo "Built extension into $(pwd)/out"
