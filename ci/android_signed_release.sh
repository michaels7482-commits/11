#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

DIST="${SOS_RELEASE_DIST_DIR:-$ROOT/dist/release}"
mkdir -p "$DIST"
LOG="$DIST/release-build.log"
STATUS="$DIST/status.txt"
SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="${SOURCE_SHA:0:12}"
APK_SRC="$ROOT/app/build/outputs/apk/release/app-release.apk"
AAB_SRC="$ROOT/app/build/outputs/bundle/release/app-release.aab"
APK_OUT="$DIST/LO_MEHAKIM_SOS_RELEASE_${SHORT_SHA}.apk"
AAB_OUT="$DIST/LO_MEHAKIM_SOS_PLAY_${SHORT_SHA}.aab"
EXPECTED_APP_ID="app.lomehakim.sos"
EXPECTED_VERSION_CODE="10000"
EXPECTED_VERSION_NAME="1.0.0"
EXPECTED_MIN_SDK="26"
EXPECTED_TARGET_SDK="36"

exec > >(tee "$LOG") 2>&1

finalize() {
  code=$?
  trap - EXIT
  set +e
  {
    echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_sha=$SOURCE_SHA"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"
  printf '%s\n' "$SOURCE_SHA" > "$DIST/SOURCE_COMMIT.txt"
  exit "$code"
}
trap finalize EXIT

step() { printf '\n===== %s =====\n' "$1"; }
latest_build_tool() {
  local name="$1"
  find "$ANDROID_HOME/build-tools" -type f -name "$name" 2>/dev/null | sort -V | tail -n 1 || true
}

step "Protected signing inputs"
: "${RELEASE_STORE_FILE:?RELEASE_STORE_FILE is required}"
: "${RELEASE_STORE_PASSWORD:?RELEASE_STORE_PASSWORD is required}"
: "${RELEASE_KEY_ALIAS:?RELEASE_KEY_ALIAS is required}"
: "${RELEASE_KEY_PASSWORD:?RELEASE_KEY_PASSWORD is required}"
test -f "$RELEASE_STORE_FILE" || { echo "RELEASE_SIGNING_FAIL: keystore file not found" >&2; exit 61; }
chmod 600 "$RELEASE_STORE_FILE" 2>/dev/null || true

step "Environment"
command -v java >/dev/null
command -v python3 >/dev/null
command -v unzip >/dev/null
command -v keytool >/dev/null
command -v jarsigner >/dev/null
java -version

if [ -z "${ANDROID_HOME:-}" ] && [ -n "${ANDROID_SDK_ROOT:-}" ]; then export ANDROID_HOME="$ANDROID_SDK_ROOT"; fi
if [ -z "${ANDROID_SDK_ROOT:-}" ] && [ -n "${ANDROID_HOME:-}" ]; then export ANDROID_SDK_ROOT="$ANDROID_HOME"; fi
NEED_ANDROID_BOOTSTRAP=0
if [ -z "${ANDROID_HOME:-}" ] || [ ! -d "${ANDROID_HOME:-/nonexistent}" ]; then NEED_ANDROID_BOOTSTRAP=1
elif [ ! -f "$ANDROID_HOME/platforms/android-36/android.jar" ]; then NEED_ANDROID_BOOTSTRAP=1
elif ! find "$ANDROID_HOME/build-tools" -type f -name aapt2 -print -quit 2>/dev/null | grep -q .; then NEED_ANDROID_BOOTSTRAP=1
fi
if [ "$NEED_ANDROID_BOOTSTRAP" = "1" ]; then
  step "Portable Android SDK 36 bootstrap"
  # shellcheck disable=SC1091
  source "$ROOT/ci/bootstrap_android_sdk.sh"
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
    command -v curl >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: curl missing" >&2; exit 62; }
    mkdir -p "$GRADLE_BASE"
    curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o /tmp/sos-gradle.zip
    unzip -q -o /tmp/sos-gradle.zip -d "$GRADLE_BASE"
  fi
fi
"$GRADLE_BIN" --version

step "Canonical release preflight"
python3 tools/preflight_all.py

# A release artifact may only be built from tracked source that already matches config.
git diff --exit-code -- .

step "Verify upload keystore alias"
keytool -list -keystore "$RELEASE_STORE_FILE" -storepass "$RELEASE_STORE_PASSWORD" -alias "$RELEASE_KEY_ALIAS" >/dev/null

step "Build signed release APK + AAB"
"$GRADLE_BIN" :app:clean :app:assembleRelease :app:bundleRelease :app:lintRelease --stacktrace
test -s "$APK_SRC"
test -s "$AAB_SRC"

AAPT2="$(latest_build_tool aapt2)"
APKSIGNER="$(latest_build_tool apksigner)"
ZIPALIGN="$(latest_build_tool zipalign)"
test -x "$AAPT2" || { echo "BUILD_TOOLCHAIN_FAIL: aapt2 missing" >&2; exit 63; }
test -x "$APKSIGNER" || { echo "BUILD_TOOLCHAIN_FAIL: apksigner missing" >&2; exit 64; }

step "Release APK identity + permission verification"
"$AAPT2" dump badging "$APK_SRC" | tee "$DIST/APK_BADGING.txt"
grep -Eq "^package: name='${EXPECTED_APP_ID}' .*versionCode='${EXPECTED_VERSION_CODE}' .*versionName='${EXPECTED_VERSION_NAME}'" "$DIST/APK_BADGING.txt" || { echo "RELEASE_VERIFY_FAIL: package/version mismatch" >&2; exit 65; }
grep -Fq "sdkVersion:'${EXPECTED_MIN_SDK}'" "$DIST/APK_BADGING.txt" || { echo "RELEASE_VERIFY_FAIL: minSdk mismatch" >&2; exit 66; }
grep -Fq "targetSdkVersion:'${EXPECTED_TARGET_SDK}'" "$DIST/APK_BADGING.txt" || { echo "RELEASE_VERIFY_FAIL: targetSdk mismatch" >&2; exit 67; }
grep -Fq "uses-permission: name='android.permission.SEND_SMS'" "$DIST/APK_BADGING.txt" || { echo "RELEASE_VERIFY_FAIL: SEND_SMS missing" >&2; exit 68; }
for forbidden in android.permission.READ_SMS android.permission.RECEIVE_SMS android.permission.READ_CONTACTS android.permission.ACCESS_FINE_LOCATION android.permission.ACCESS_COARSE_LOCATION android.permission.RECORD_AUDIO android.permission.CALL_PHONE android.permission.INTERNET; do
  if grep -Fq "uses-permission: name='${forbidden}'" "$DIST/APK_BADGING.txt"; then
    echo "RELEASE_VERIFY_FAIL: forbidden permission present: $forbidden" >&2
    exit 69
  fi
done

step "Release signatures"
"$APKSIGNER" verify --verbose --print-certs "$APK_SRC" | tee "$DIST/APK_SIGNATURE.txt"
jarsigner -verify -strict -certs "$AAB_SRC" > "$DIST/AAB_SIGNATURE.txt" 2>&1 || {
  cat "$DIST/AAB_SIGNATURE.txt" >&2
  echo "RELEASE_VERIFY_FAIL: AAB JAR signature verification failed" >&2
  exit 70
}
cat "$DIST/AAB_SIGNATURE.txt"

step "Native/16 KB readiness"
unzip -tq "$APK_SRC" >/dev/null
unzip -tq "$AAB_SRC" >/dev/null
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then echo "RELEASE_VERIFY_FAIL: native .so requires explicit ELF 16 KB review" >&2; exit 71; fi
if unzip -Z1 "$AAB_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then echo "RELEASE_VERIFY_FAIL: AAB native .so requires explicit ELF 16 KB review" >&2; exit 72; fi
if [ -n "$ZIPALIGN" ] && [ -x "$ZIPALIGN" ]; then
  "$ZIPALIGN" -c -P 16 -v 4 "$APK_SRC" | tee "$DIST/ZIPALIGN_16KB.txt"
else
  echo "ZIPALIGN_16KB=NOT_RUN_TOOL_MISSING" | tee "$DIST/ZIPALIGN_16KB.txt"
fi

step "Release evidence bundle"
cp "$APK_SRC" "$APK_OUT"
cp "$AAB_SRC" "$AAB_OUT"
sha256sum "$APK_OUT" "$AAB_OUT" | tee "$DIST/SHA256SUMS.txt"
printf '%s\n' "$SOURCE_SHA" | tee "$DIST/SOURCE_COMMIT.txt"
cp org-config/content-he.json "$DIST/RELEASE_CONTENT_HE.json"
cp org-config/theme-he.json "$DIST/RELEASE_THEME_HE.json"
cp org-config/store-listing-he.json "$DIST/RELEASE_STORE_LISTING_HE.json"
cp docs/PRIVACY_HE.md "$DIST/RELEASE_PRIVACY_HE.md"
cp web/privacy.html "$DIST/RELEASE_PUBLIC_PRIVACY.html"
cp docs/GOOGLE_PLAY_DATA_SAFETY_HE.md "$DIST/GOOGLE_PLAY_DATA_SAFETY_HE.md"
cp docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md "$DIST/GOOGLE_PLAY_SMS_DECLARATION_HE.md"

cat > "$DIST/README.txt" <<EOF
SOS signed Android release evidence
source_sha=$SOURCE_SHA
apk=$(basename "$APK_OUT")
aab=$(basename "$AAB_OUT")
apk_signature_verified=1
aab_signature_verified=1
artifact_identity_verified=1
merged_sensitive_permissions_verified=1
NOTE: Google Play submission still requires Play Console review, Permissions Declaration, Data Safety and the physical-device/SIM acceptance gate.
EOF

step "PASS"
echo "SOS_SIGNED_RELEASE_PASS source_sha=$SOURCE_SHA"
