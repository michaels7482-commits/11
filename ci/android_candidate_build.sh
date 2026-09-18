#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

DIST="${SOS_DIST_DIR:-$ROOT/dist/ci}"
LOG="$DIST/build.log"
STATUS="$DIST/status.txt"
SOURCE_SHA="$(git rev-parse HEAD)"
SOURCE_BRANCH="$(git symbolic-ref --quiet --short HEAD || echo detached)"
SHORT_SHA="${SOURCE_SHA:0:12}"
APK_SRC="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
AAB_SRC="$ROOT/app/build/outputs/bundle/release/app-release.aab"
APK_OUT="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
AAB_OUT="$DIST/LO_MEHAKIM_SOS_UNSIGNED_TEST_${SHORT_SHA}.aab"
VERIFY_REPRO="${SOS_VERIFY_REPRODUCIBLE:-0}"
EXPECTED_APP_ID="app.lomehakim.sos"
EXPECTED_VERSION_CODE="10000"
EXPECTED_VERSION_NAME="1.0.0"
EXPECTED_MIN_SDK="26"
EXPECTED_TARGET_SDK="36"
BUILD_TOOLS_VERSION="36.0.0"

rm -rf "$DIST"
rm -rf "$ROOT/app/build/outputs/apk/debug" "$ROOT/app/build/outputs/bundle/release"
mkdir -p "$DIST"
exec > >(tee "$LOG") 2>&1

sha256_digest() {
  python3 - "$1" <<'PY'
import hashlib
import sys

path = sys.argv[1]
h = hashlib.sha256()
with open(path, "rb") as fh:
    for chunk in iter(lambda: fh.read(1024 * 1024), b""):
        h.update(chunk)
print(h.hexdigest())
PY
}

sha256_emit() {
  local f
  for f in "$@"; do
    test -s "$f" || continue
    printf '%s  %s\n' "$(sha256_digest "$f")" "$f"
  done
}

finalize() {
  code=$?
  trap - EXIT
  set +e
  if [ "$code" -eq 0 ]; then
    if [ -s "$APK_SRC" ]; then cp "$APK_SRC" "$APK_OUT"; fi
    if [ -s "$AAB_SRC" ]; then cp "$AAB_SRC" "$AAB_OUT"; fi
    sha256_emit "$APK_OUT" "$AAB_OUT" > "$DIST/SHA256SUMS.txt"
  else
    rm -f "$APK_OUT" "$AAB_OUT" "$DIST/SHA256SUMS.txt"
    rm -f "$DIST/APK_BADGING.txt" "$DIST/APK_SIGNATURE.txt" "$DIST/ARTIFACT_METADATA.txt" "$DIST/ARTIFACT_VERIFICATION.json"
    rm -f "$DIST/NATIVE_LIBS_16KB_GATE.txt" "$DIST/ZIPALIGN_16KB.txt" "$DIST/REPRODUCIBILITY.txt"
    rm -f "$DIST/FIRST_BUILD.apk" "$DIST/FIRST_BUILD.aab"
  fi
  printf '%s\n' "$SOURCE_SHA" > "$DIST/SOURCE_COMMIT.txt"
  {
    echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_branch=$SOURCE_BRANCH"
    echo "source_sha=$SOURCE_SHA"
    echo "reproducibility_requested=$VERIFY_REPRO"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"
  exit "$code"
}
trap finalize EXIT

step() { printf '\n===== %s =====\n' "$1"; }
exact_build_tool() {
  local name="$1"
  local tool="$ANDROID_HOME/build-tools/$BUILD_TOOLS_VERSION/$name"
  if [ -x "$tool" ]; then printf '%s\n' "$tool"; fi
}

step "Exact provider checkout"
PROVIDER_ASSERT_SCRIPT="${SOS_PROVIDER_ASSERT_SCRIPT:-$ROOT/ci/assert_provider_checkout.sh}"
[ -f "$PROVIDER_ASSERT_SCRIPT" ] || { echo "PROVIDER_CHECKOUT_FAIL: assertion script missing: $PROVIDER_ASSERT_SCRIPT" >&2; exit 29; }
bash "$PROVIDER_ASSERT_SCRIPT"

step "Host architecture"
HOST_OS="$(uname -s 2>/dev/null || echo unknown)"
HOST_ARCH="$(uname -m 2>/dev/null || echo unknown)"
echo "host_os=$HOST_OS"
echo "host_arch=$HOST_ARCH"
case "$HOST_OS:$HOST_ARCH" in
  Linux:aarch64|Linux:arm64)
    echo "BUILD_TOOLCHAIN_FAIL: Linux ARM64 is not an approved SOS Android build host; Android Build Tools 36 host binaries (including aapt2) are incompatible here. Use Linux x86_64 or a supported macOS Android builder." >&2
    exit 30
    ;;
esac

step "Environment"
command -v bash >/dev/null
command -v python3 >/dev/null
command -v java >/dev/null
command -v unzip >/dev/null
java -version
python3 --version

if [ -z "${ANDROID_HOME:-}" ] && [ -n "${ANDROID_SDK_ROOT:-}" ]; then export ANDROID_HOME="$ANDROID_SDK_ROOT"; fi
if [ -z "${ANDROID_SDK_ROOT:-}" ] && [ -n "${ANDROID_HOME:-}" ]; then export ANDROID_SDK_ROOT="$ANDROID_HOME"; fi

NEED_ANDROID_BOOTSTRAP=0
if [ -z "${ANDROID_HOME:-}" ] || [ ! -d "${ANDROID_HOME:-/nonexistent}" ]; then
  NEED_ANDROID_BOOTSTRAP=1
elif [ ! -f "$ANDROID_HOME/platforms/android-36/android.jar" ]; then
  NEED_ANDROID_BOOTSTRAP=1
elif [ ! -x "$ANDROID_HOME/build-tools/$BUILD_TOOLS_VERSION/aapt2" ] \
  || [ ! -x "$ANDROID_HOME/build-tools/$BUILD_TOOLS_VERSION/apksigner" ] \
  || [ ! -x "$ANDROID_HOME/build-tools/$BUILD_TOOLS_VERSION/zipalign" ]; then
  NEED_ANDROID_BOOTSTRAP=1
fi
if [ "$NEED_ANDROID_BOOTSTRAP" = "1" ]; then
  step "Portable Android SDK 36 bootstrap"
  if [ "$HOST_OS" != "Linux" ]; then
    echo "BUILD_TOOLCHAIN_FAIL: Android SDK bootstrap is Linux-only; macOS providers must supply Android SDK platform 36 + complete Build Tools $BUILD_TOOLS_VERSION in their image." >&2
    exit 46
  fi
  source "$ROOT/ci/bootstrap_android_sdk.sh"
fi
if [ -z "${ANDROID_HOME:-}" ] || [ ! -d "$ANDROID_HOME" ]; then echo "BUILD_TOOLCHAIN_FAIL: ANDROID_HOME/ANDROID_SDK_ROOT is missing after bootstrap." >&2; exit 31; fi

step "Gradle 8.13"
GRADLE_VERSION="8.13"
GRADLE_SHA256="20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78"
if command -v gradle >/dev/null 2>&1 && gradle --version | grep -q "Gradle ${GRADLE_VERSION}"; then
  GRADLE_BIN="$(command -v gradle)"
else
  GRADLE_BASE="${HOME:-/tmp}/.cache/sos-gradle"
  GRADLE_DIR="$GRADLE_BASE/gradle-${GRADLE_VERSION}"
  GRADLE_BIN="$GRADLE_DIR/bin/gradle"
  if [ ! -x "$GRADLE_BIN" ]; then
    command -v curl >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: curl missing" >&2; exit 32; }
    mkdir -p "$GRADLE_BASE"
    GRADLE_ZIP="$GRADLE_BASE/gradle-${GRADLE_VERSION}-bin.zip"
    curl -fsSL --retry 2 --retry-all-errors "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o "$GRADLE_ZIP"
    ACTUAL_GRADLE_SHA256="$(sha256_digest "$GRADLE_ZIP")"
    if [ "$ACTUAL_GRADLE_SHA256" != "$GRADLE_SHA256" ]; then
      rm -f "$GRADLE_ZIP"
      echo "BUILD_TOOLCHAIN_FAIL: Gradle ${GRADLE_VERSION} SHA-256 mismatch; archive rejected." >&2
      exit 33
    fi
    rm -rf "$GRADLE_DIR"
    unzip -q "$GRADLE_ZIP" -d "$GRADLE_BASE"
    test -x "$GRADLE_BIN" || { echo "BUILD_TOOLCHAIN_FAIL: verified Gradle archive did not produce expected executable." >&2; exit 33; }
  fi
fi
"$GRADLE_BIN" --version

step "Canonical product preflight"
python3 tools/preflight_all.py

step "Android debug APK + unsigned structural test AAB"
"$GRADLE_BIN" :app:assembleDebug :app:bundleRelease --stacktrace
test -s "$APK_SRC"
test -s "$AAB_SRC"

step "Shared cross-platform APK/AAB artifact contract"
python3 tools/verify_android_candidate_artifacts.py --apk "$APK_SRC" --aab "$AAB_SRC" --evidence-dir "$DIST"

step "Android lint"
"$GRADLE_BIN" :app:lintDebug :app:lintRelease --stacktrace

step "Artifact integrity"
unzip -tq "$APK_SRC" >/dev/null
unzip -tq "$AAB_SRC" >/dev/null
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then echo "BUILD_TOOLCHAIN_FAIL: native .so detected in APK; explicit 16 KB ELF review required." >&2; exit 34; fi
if unzip -Z1 "$AAB_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then echo "BUILD_TOOLCHAIN_FAIL: native .so detected in AAB; explicit 16 KB ELF/page-alignment review required before Play evidence." >&2; exit 37; fi
printf 'APK_NATIVE_SO=0\nAAB_NATIVE_SO=0\n' | tee "$DIST/NATIVE_LIBS_16KB_GATE.txt"
unzip -Z1 "$AAB_SRC" | grep -Fxq 'base/manifest/AndroidManifest.xml' || { echo "ARTIFACT_VERIFY_FAIL: AAB missing base/manifest/AndroidManifest.xml" >&2; exit 38; }

AAPT2="$(exact_build_tool aapt2)"
APKSIGNER="$(exact_build_tool apksigner)"
ZIPALIGN="$(exact_build_tool zipalign)"
[ -n "$AAPT2" ] && [ -x "$AAPT2" ] || { echo "BUILD_TOOLCHAIN_FAIL: Build Tools $BUILD_TOOLS_VERSION aapt2 required for APK identity/permission verification." >&2; exit 39; }
[ -n "$APKSIGNER" ] && [ -x "$APKSIGNER" ] || { echo "BUILD_TOOLCHAIN_FAIL: Build Tools $BUILD_TOOLS_VERSION apksigner required for APK signature verification." >&2; exit 40; }
[ -n "$ZIPALIGN" ] && [ -x "$ZIPALIGN" ] || { echo "BUILD_TOOLCHAIN_FAIL: Build Tools $BUILD_TOOLS_VERSION zipalign is required for mandatory 16 KB APK alignment evidence." >&2; exit 49; }

step "APK identity + SDK + permission verification"
BADGING="$DIST/APK_BADGING.txt"
"$AAPT2" dump badging "$APK_SRC" | tee "$BADGING"
grep -Eq "^package: name='${EXPECTED_APP_ID}' .*versionCode='${EXPECTED_VERSION_CODE}' .*versionName='${EXPECTED_VERSION_NAME}'" "$BADGING" || { echo "ARTIFACT_VERIFY_FAIL: APK package/version identity mismatch." >&2; exit 41; }
grep -Eq "^(sdkVersion|minSdkVersion):'${EXPECTED_MIN_SDK}'" "$BADGING" || { echo "ARTIFACT_VERIFY_FAIL: APK minSdk mismatch." >&2; exit 42; }
grep -Fq "targetSdkVersion:'${EXPECTED_TARGET_SDK}'" "$BADGING" || { echo "ARTIFACT_VERIFY_FAIL: APK targetSdk mismatch." >&2; exit 43; }
grep -Fq "uses-permission: name='android.permission.SEND_SMS'" "$BADGING" || { echo "ARTIFACT_VERIFY_FAIL: required SEND_SMS missing from merged APK." >&2; exit 44; }
for forbidden in android.permission.READ_SMS android.permission.RECEIVE_SMS android.permission.READ_CONTACTS android.permission.ACCESS_FINE_LOCATION android.permission.ACCESS_COARSE_LOCATION android.permission.RECORD_AUDIO android.permission.CALL_PHONE android.permission.INTERNET; do
  if grep -Fq "uses-permission: name='${forbidden}'" "$BADGING"; then echo "ARTIFACT_VERIFY_FAIL: forbidden permission present in merged APK: ${forbidden}" >&2; exit 45; fi
done
{
  echo "application_id=$EXPECTED_APP_ID"
  echo "version_code=$EXPECTED_VERSION_CODE"
  echo "version_name=$EXPECTED_VERSION_NAME"
  echo "min_sdk=$EXPECTED_MIN_SDK"
  echo "target_sdk=$EXPECTED_TARGET_SDK"
  echo "build_tools_version=$BUILD_TOOLS_VERSION"
  echo "required_permission=android.permission.SEND_SMS"
  echo "forbidden_sensitive_permissions=ABSENT"
  echo "apk_native_so=0"
  echo "aab_native_so=0"
  echo "aab_play_upload_ready=0"
} | tee "$DIST/ARTIFACT_METADATA.txt"

step "APK signature verification"
"$APKSIGNER" verify --verbose --print-certs "$APK_SRC" | tee "$DIST/APK_SIGNATURE.txt"
step "16 KB APK zip alignment"
"$ZIPALIGN" -c -P 16 -v 4 "$APK_SRC" | tee "$DIST/ZIPALIGN_16KB.txt"

step "Copy first-build evidence"
cp "$APK_SRC" "$APK_OUT"
cp "$AAB_SRC" "$AAB_OUT"
sha256_emit "$APK_OUT" "$AAB_OUT" | tee "$DIST/SHA256SUMS.txt"
printf '%s\n' "$SOURCE_SHA" | tee "$DIST/SOURCE_COMMIT.txt"

if [ "$VERIFY_REPRO" = "1" ]; then
  step "Reproducibility: second clean build"
  FIRST_APK_SHA="$(sha256_digest "$APK_SRC")"
  FIRST_AAB_SHA="$(sha256_digest "$AAB_SRC")"
  cp "$APK_SRC" "$DIST/FIRST_BUILD.apk"
  cp "$AAB_SRC" "$DIST/FIRST_BUILD.aab"
  "$GRADLE_BIN" :app:clean :app:assembleDebug :app:bundleRelease --stacktrace
  test -s "$APK_SRC"
  test -s "$AAB_SRC"
  SECOND_APK_SHA="$(sha256_digest "$APK_SRC")"
  SECOND_AAB_SHA="$(sha256_digest "$AAB_SRC")"
  {
    echo "first_apk_sha256=$FIRST_APK_SHA"
    echo "second_apk_sha256=$SECOND_APK_SHA"
    echo "first_aab_sha256=$FIRST_AAB_SHA"
    echo "second_aab_sha256=$SECOND_AAB_SHA"
  } | tee "$DIST/REPRODUCIBILITY.txt"
  [ "$FIRST_APK_SHA" = "$SECOND_APK_SHA" ] || { echo "REPRODUCIBILITY_FAIL: APK bytes differ across clean builds." >&2; exit 35; }
  [ "$FIRST_AAB_SHA" = "$SECOND_AAB_SHA" ] || { echo "REPRODUCIBILITY_FAIL: AAB bytes differ across clean builds." >&2; exit 36; }
  echo "REPRODUCIBILITY_PASS=1" >> "$DIST/REPRODUCIBILITY.txt"
  cp "$APK_SRC" "$APK_OUT"
  cp "$AAB_SRC" "$AAB_OUT"
  sha256_emit "$APK_OUT" "$AAB_OUT" > "$DIST/SHA256SUMS.txt"
else
  echo "REPRODUCIBILITY_NOT_RUN=fast-candidate-mode" > "$DIST/REPRODUCIBILITY.txt"
fi

cat > "$DIST/README.txt" <<EOF
SOS Android candidate build evidence
source_sha=$SOURCE_SHA
apk=$(basename "$APK_OUT")
aab=$(basename "$AAB_OUT")
reproducibility_requested=$VERIFY_REPRO
artifact_identity_verified=1
apk_signature_verified=1
merged_sensitive_permissions_verified=1
shared_artifact_verifier=1
build_tools_version=$BUILD_TOOLS_VERSION
zipalign_16kb_verified=1
sha256_engine=python3-hashlib
aab_kind=UNSIGNED_STRUCTURAL_TEST
play_upload_ready=0
NOTE: This AAB is an unsigned/unverified build-test artifact. It is NOT a Google Play upload candidate. Use only the protected signed-release path for Play.
EOF

step "PASS"
echo "SOS_ANDROID_BUILD_PASS source_sha=$SOURCE_SHA"
