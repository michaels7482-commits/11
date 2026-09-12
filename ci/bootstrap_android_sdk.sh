#!/usr/bin/env bash
set -euo pipefail

# Portable Android SDK bootstrap for generic Linux workers.
# Safe default: never silently accepts Google's SDK license terms on behalf of a user.
# If the CI/account owner has already accepted those terms for this environment, set:
#   SOS_ANDROID_SDK_LICENSES_ACCEPTED=1
# Otherwise prefer an Android-ready image/provider and this script exits clearly.

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-${HOME:-/tmp}/android-sdk}}"
CMDLINE_REV="15859902"
CMDLINE_ZIP="commandlinetools-linux-${CMDLINE_REV}_latest.zip"
CMDLINE_URL="https://dl.google.com/android/repository/${CMDLINE_ZIP}"
TOOLS_DIR="$SDK_ROOT/cmdline-tools/latest"
SDKMANAGER="$TOOLS_DIR/bin/sdkmanager"

export ANDROID_SDK_ROOT="$SDK_ROOT"
export ANDROID_HOME="$SDK_ROOT"
export PATH="$TOOLS_DIR/bin:$SDK_ROOT/platform-tools:$SDK_ROOT/build-tools/36.0.0:$PATH"

need_pkg() {
  local path="$1"
  [ -e "$path" ] || return 0
  return 1
}

if [ ! -x "$SDKMANAGER" ]; then
  command -v curl >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: curl missing" >&2; exit 41; }
  command -v unzip >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: unzip missing" >&2; exit 42; }
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
  mkdir -p "$SDK_ROOT/cmdline-tools"
  echo "Downloading official Android command-line tools revision $CMDLINE_REV..."
  curl -fL --retry 3 --retry-delay 2 "$CMDLINE_URL" -o "$tmp/$CMDLINE_ZIP"
  unzip -q "$tmp/$CMDLINE_ZIP" -d "$tmp/unpacked"
  rm -rf "$TOOLS_DIR"
  mkdir -p "$TOOLS_DIR"
  cp -R "$tmp/unpacked/cmdline-tools/." "$TOOLS_DIR/"
fi

if need_pkg "$SDK_ROOT/platforms/android-36/android.jar" \
   || need_pkg "$SDK_ROOT/build-tools/36.0.0/aapt2" \
   || need_pkg "$SDK_ROOT/platform-tools/adb"; then
  if [ "${SOS_ANDROID_SDK_LICENSES_ACCEPTED:-0}" != "1" ]; then
    cat >&2 <<'EOF'
BUILD_TOOLCHAIN_BLOCKED: Android SDK packages are missing and license acceptance is not recorded.
Use an Android-ready CI image, or after the CI/account owner has accepted Google's Android SDK terms,
set SOS_ANDROID_SDK_LICENSES_ACCEPTED=1 for this trusted build environment.
EOF
    exit 43
  fi
  yes | "$SDKMANAGER" --sdk_root="$SDK_ROOT" --licenses >/dev/null
  "$SDKMANAGER" --sdk_root="$SDK_ROOT" \
    "platforms;android-36" \
    "build-tools;36.0.0" \
    "platform-tools"
fi

printf 'ANDROID_SDK_ROOT=%s\n' "$SDK_ROOT"
printf 'ANDROID_HOME=%s\n' "$SDK_ROOT"
"$SDKMANAGER" --version || true
