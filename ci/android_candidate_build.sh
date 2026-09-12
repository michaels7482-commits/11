#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

DIST="${SOS_DIST_DIR:-$ROOT/dist/ci}"
mkdir -p "$DIST"
LOG="$DIST/build.log"
STATUS="$DIST/status.txt"
SOURCE_SHA="$(git rev-parse HEAD)"
SOURCE_BRANCH="$(git symbolic-ref --quiet --short HEAD || echo detached)"
SHORT_SHA="${SOURCE_SHA:0:12}"
APK_SRC="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
AAB_SRC="$ROOT/app/build/outputs/bundle/release/app-release.aab"
APK_OUT="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
AAB_OUT="$DIST/LO_MEHAKIM_SOS_PLAY_TEST_${SHORT_SHA}.aab"

exec > >(tee "$LOG") 2>&1

finalize() {
  code=$?
  trap - EXIT
  set +e
  {
    echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_branch=$SOURCE_BRANCH"
    echo "source_sha=$SOURCE_SHA"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"
  if [ -s "$APK_SRC" ]; then cp "$APK_SRC" "$APK_OUT"; fi
  if [ -s "$AAB_SRC" ]; then cp "$AAB_SRC" "$AAB_OUT"; fi
  : > "$DIST/SHA256SUMS.txt"
  for f in "$APK_OUT" "$AAB_OUT"; do
    [ -s "$f" ] && sha256sum "$f" >> "$DIST/SHA256SUMS.txt"
  done
  printf '%s\n' "$SOURCE_SHA" > "$DIST/SOURCE_COMMIT.txt"
  exit "$code"
}
trap finalize EXIT

step() { printf '\n===== %s =====\n' "$1"; }

step "Environment"
command -v bash >/dev/null
command -v python3 >/dev/null
command -v java >/dev/null
java -version
python3 --version

if [ -z "${ANDROID_HOME:-}" ] && [ -n "${ANDROID_SDK_ROOT:-}" ]; then
  export ANDROID_HOME="$ANDROID_SDK_ROOT"
fi
if [ -z "${ANDROID_SDK_ROOT:-}" ] && [ -n "${ANDROID_HOME:-}" ]; then
  export ANDROID_SDK_ROOT="$ANDROID_HOME"
fi
if [ -z "${ANDROID_HOME:-}" ] || [ ! -d "$ANDROID_HOME" ]; then
  echo "BUILD_TOOLCHAIN_FAIL: ANDROID_HOME/ANDROID_SDK_ROOT is missing." >&2
  exit 31
fi

step "Gradle 8.13"
GRADLE_VERSION=8.13
if command -v gradle >/dev/null 2>&1 && gradle --version | grep -q "Gradle ${GRADLE_VERSION}"; then
  GRADLE_BIN="$(command -v gradle)"
else
  GRADLE_BASE="${HOME:-/tmp}/.cache/sos-gradle"
  GRADLE_DIR="$GRADLE_BASE/gradle-${GRADLE_VERSION}"
  GRADLE_BIN="$GRADLE_DIR/bin/gradle"
  if [ ! -x "$GRADLE_BIN" ]; then
    command -v curl >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: curl missing" >&2; exit 32; }
    command -v unzip >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: unzip missing" >&2; exit 33; }
    mkdir -p "$GRADLE_BASE"
    curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o /tmp/sos-gradle.zip
    unzip -q -o /tmp/sos-gradle.zip -d "$GRADLE_BASE"
  fi
fi
"$GRADLE_BIN" --version

step "Canonical product preflight"
python3 tools/preflight_all.py

step "Android debug APK + Play test AAB"
"$GRADLE_BIN" :app:assembleDebug :app:bundleRelease --stacktrace

test -s "$APK_SRC"
test -s "$AAB_SRC"

step "Android lint"
"$GRADLE_BIN" :app:lintDebug :app:lintRelease --stacktrace

step "Artifact integrity"
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then
  echo "BUILD_TOOLCHAIN_FAIL: native .so detected; explicit 16 KB ELF review required." >&2
  exit 34
fi
unzip -tq "$APK_SRC" >/dev/null
unzip -tq "$AAB_SRC" >/dev/null

step "Copy evidence"
cp "$APK_SRC" "$APK_OUT"
cp "$AAB_SRC" "$AAB_OUT"
sha256sum "$APK_OUT" "$AAB_OUT" | tee "$DIST/SHA256SUMS.txt"
printf '%s\n' "$SOURCE_SHA" | tee "$DIST/SOURCE_COMMIT.txt"

cat > "$DIST/README.txt" <<EOF
SOS Android candidate build evidence
source_sha=$SOURCE_SHA
apk=$(basename "$APK_OUT")
aab=$(basename "$AAB_OUT")
NOTE: AAB is a build-verification artifact unless release signing credentials were injected by an approved release path. Do not upload an unsigned/unverified AAB to Google Play.
EOF

step "PASS"
echo "SOS_ANDROID_BUILD_PASS source_sha=$SOURCE_SHA"
