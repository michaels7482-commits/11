#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
SOURCE_BRANCH="$(git symbolic-ref --quiet --short HEAD || echo candidate/sos-integrated-2026-09-12)"
DIST="$ROOT/dist/codespace"
mkdir -p "$DIST"
LOG="$DIST/build.log"
STATUS="$DIST/status.txt"
APK_SRC="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="$(git rev-parse --short=12 HEAD)"
APK_OUT="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
APK_B64="$APK_OUT.b64"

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

  if [ -s "$APK_SRC" ]; then
    cp "$APK_SRC" "$APK_OUT"
    sha256sum "$APK_OUT" > "$DIST/SHA256.txt"
    base64 -w 0 "$APK_OUT" > "$APK_B64"
  fi

  git config user.name "SOS Codespaces Builder"
  git config user.email "sos-codespaces@users.noreply.github.com"
  git add -f "$DIST"
  git commit -m "ci: Codespaces SOS evidence ${SHORT_SHA}" || true
  git push origin "HEAD:$SOURCE_BRANCH" || true
  exit "$code"
}
trap finalize EXIT

step() { printf '\n===== %s =====\n' "$1"; }

step "Environment"
command -v python3 >/dev/null
command -v node >/dev/null
command -v java >/dev/null
command -v sdkmanager >/dev/null
java -version
python3 --version
node --version
sdkmanager --version

step "Gradle 8.13"
GRADLE_VERSION=8.13
GRADLE_DIR="/opt/gradle/gradle-${GRADLE_VERSION}"
if [ ! -x "$GRADLE_DIR/bin/gradle" ]; then
  mkdir -p /opt/gradle
  curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o /tmp/gradle.zip
  unzip -q -o /tmp/gradle.zip -d /opt/gradle
fi
export PATH="$GRADLE_DIR/bin:$PATH"
gradle --version

step "Canonical static preflight"
python3 tools/preflight_all.py

step "Android build"
gradle :app:assembleDebug --stacktrace
test -s "$APK_SRC"

step "Android 16 / 16 KB fail-closed gate"
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then
  echo 'Native .so library detected: explicit 16 KB ELF alignment review is required.' >&2
  exit 1
fi

step "Android lint"
gradle :app:lintDebug --stacktrace

step "Local PWA smoke"
(
  cd web
  python3 -m http.server 8765 >/tmp/pwa-http.log 2>&1 &
  pid=$!
  trap 'kill $pid || true' EXIT
  sleep 2
  curl --fail --silent http://127.0.0.1:8765/ | grep -Fq 'לא מחכים לקצה'
  curl --fail --silent http://127.0.0.1:8765/ | grep -Fq 'הרמזור פונה רק לאנשים שלך'
  curl --fail --silent http://127.0.0.1:8765/manifest.webmanifest | grep -Fq 'standalone'
  curl --fail --silent http://127.0.0.1:8765/sw.js | grep -Fq 'lo-mehakim-v2'
)

step "PASS"
echo "Codespaces candidate passed canonical preflight, Android build, lint, 16KB gate and PWA smoke."
