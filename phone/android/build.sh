#!/bin/bash
# Build the Android app with the plain Android SDK tools:  phone/android/build.sh VERSION OUTPUT.apk
# Needs ANDROID_HOME and Java. Signs with KEYSTORE (a .p12 file) and KEYSTORE_PASS, or with a throw-away key for tests.
set -euo pipefail
version=$1; out=$(realpath -m "$2" 2>/dev/null || echo "$PWD/$2")
here=$(cd "$(dirname "$0")" && pwd); root=$here/../..; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
tools=$(ls -d "$ANDROID_HOME"/build-tools/* | sort -V | tail -1); jar=$(ls "$ANDROID_HOME"/platforms/*/android.jar | sort -V | tail -1)
IFS=. read -r a b c <<< "$version"; code=$((100000 + a * 10000 + b * 100 + c))  # higher than the private test versions, so that it installs over them

python3 "$root/phone/build.py" "$work/assets/www"
"$tools/aapt2" compile --dir "$here/res" -o "$work/res.zip"
"$tools/aapt2" link -o "$work/app.apk" -I "$jar" --manifest "$here/AndroidManifest.xml" -A "$work/assets" -0 wasm -0 zip \
  --min-sdk-version 26 --target-sdk-version 34 --version-code "$code" --version-name "$version" "$work/res.zip"
mkdir "$work/classes"
javac -nowarn -source 11 -target 11 -classpath "$jar" -d "$work/classes" "$here"/src/org/aichess/game/*.java
"$tools/d8" --release --min-api 26 --lib "$jar" --output "$work" $(find "$work/classes" -name '*.class')
(cd "$work" && zip -q app.apk classes.dex)
"$tools/zipalign" -f 4 "$work/app.apk" "$work/aligned.apk"
if [ -z "${KEYSTORE:-}" ]; then
  KEYSTORE=$work/test.p12; KEYSTORE_PASS=test-only
  keytool -genkeypair -keystore "$KEYSTORE" -storetype PKCS12 -storepass "$KEYSTORE_PASS" -alias ai-chess -keyalg RSA -keysize 2048 -validity 30 -dname CN=test
fi
export KEYSTORE_PASS
"$tools/apksigner" sign --ks "$KEYSTORE" --ks-pass env:KEYSTORE_PASS --out "$out" "$work/aligned.apk"
"$tools/apksigner" verify --print-certs "$out" | head -3
ls -l "$out"
