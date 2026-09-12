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
AAB_SRC="$ROOT/app/build/outputs/bundle/release/app-release.aab"
SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="$(git rev-parse --short=12 HEAD)"
APK_OUT="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
AAB_OUT="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"
APK_B64="$APK_OUT.b64"
AAB_B64="$AAB_OUT.b64"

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
    echo "apk_kind=debug-test"
    echo "aab_kind=unsigned-structural-test-not-for-play-upload"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"

  : > "$DIST/SHA256SUMS.txt"
  if [ -s "$APK_SRC" ]; then
    cp "$APK_SRC" "$APK_OUT"
    sha256sum "$APK_OUT" >> "$DIST/SHA256SUMS.txt"
    base64 -w 0 "$APK_OUT" > "$APK_B64"
  fi
  if [ -s "$AAB_SRC" ]; then
    cp "$AAB_SRC" "$AAB_OUT"
    sha256sum "$AAB_OUT" >> "$DIST/SHA256SUMS.txt"
    base64 -w 0 "$AAB_OUT" > "$AAB_B64"
  fi

  printf '%s\n' "$SOURCE_SHA" > "$DIST/SOURCE_COMMIT.txt"
  printf '%s\n' 'This AAB is an unsigned structural test artifact. It is NOT a Google Play upload candidate.' > "$DIST/AAB_NOT_FOR_PLAY_UPLOAD.txt"
  cp org-config/content-he.json "$DIST/RELEASE_CONTENT_HE.json" 2>/dev/null || true
  cp org-config/theme-he.json "$DIST/RELEASE_THEME_HE.json" 2>/dev/null || true
  cp org-config/store-listing-he.json "$DIST/RELEASE_STORE_LISTING_HE.json" 2>/dev/null || true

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
command -v java >/dev/null
command -v sdkmanager >/dev/null
java -version
python3 --version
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

step "Android debug APK + unsigned structural AAB build"
gradle :app:assembleDebug :app:bundleRelease --stacktrace
test -s "$APK_SRC"
test -s "$AAB_SRC"

step "Android 16 / 16 KB fail-closed gate"
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then
  echo 'Native .so library detected: explicit 16 KB ELF alignment review is required.' >&2
  exit 1
fi
APK_PATH="$APK_SRC" python3 tools/check_play_future_readiness.py

step "Android lint"
gradle :app:lintDebug --stacktrace

step "Artifact evidence"
sha256sum "$APK_SRC" "$AAB_SRC"
unzip -t "$APK_SRC" >/dev/null
unzip -t "$AAB_SRC" >/dev/null

step "PASS"
echo "Codespaces candidate passed canonical preflight, debug APK + unsigned structural AAB build, lint, Android16/Play-readiness gates and artifact integrity checks."
echo "The unsigned AAB is NOT a Play upload candidate; signed release uses .github/workflows/release-product.yml with protected upload-key material."
