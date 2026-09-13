#!/usr/bin/env bash
set -euo pipefail

# Portable Android SDK bootstrap for generic Linux workers.
# Safe default: never silently accepts Google's SDK license terms on behalf of a user.
# If the CI/account owner has already accepted those terms for this environment, set:
#   SOS_ANDROID_SDK_LICENSES_ACCEPTED=1
# Otherwise prefer an Android-ready image/provider and this script exits clearly.
#
# IMPORTANT: this file is sourced by ci/android_candidate_build.sh. It must never
# install or replace the parent's EXIT trap or permanently alter shell options.

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-${HOME:-/tmp}/android-sdk}}"
CMDLINE_REV="15859902"
CMDLINE_ZIP="commandlinetools-linux-${CMDLINE_REV}_latest.zip"
CMDLINE_URL="https://dl.google.com/android/repository/${CMDLINE_ZIP}"
# Official SHA-256 published by Android Developers for the Linux command-line tools archive.
CMDLINE_SHA256="4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583"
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

require_recorded_license_acceptance() {
  if [ "${SOS_ANDROID_SDK_LICENSES_ACCEPTED:-0}" != "1" ]; then
    cat >&2 <<'EOF'
BUILD_TOOLCHAIN_BLOCKED: Android SDK components are missing and license acceptance is not recorded.
Use an Android-ready CI image, or after the CI/account owner has accepted Google's Android SDK terms,
set SOS_ANDROID_SDK_LICENSES_ACCEPTED=1 for this trusted build environment.
EOF
    exit 43
  fi
}

if [ ! -x "$SDKMANAGER" ]; then
  # The command-line tools download itself is distributed under the Android SDK terms.
  # Do not download it before valid acceptance has already been recorded for this environment.
  require_recorded_license_acceptance
  command -v curl >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: curl missing" >&2; exit 41; }
  command -v unzip >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: unzip missing" >&2; exit 42; }
  command -v sha256sum >/dev/null || { echo "BUILD_TOOLCHAIN_FAIL: sha256sum missing" >&2; exit 47; }
  tmp="$(mktemp -d)"
  mkdir -p "$SDK_ROOT/cmdline-tools"
  echo "Downloading official Android command-line tools revision $CMDLINE_REV..."
  if ! curl -fL --retry 3 --retry-delay 2 "$CMDLINE_URL" -o "$tmp/$CMDLINE_ZIP"; then
    rm -rf "$tmp"
    echo "BUILD_TOOLCHAIN_FAIL: Android command-line tools download failed." >&2
    exit 44
  fi
  if ! printf '%s  %s\n' "$CMDLINE_SHA256" "$tmp/$CMDLINE_ZIP" | sha256sum -c -; then
    rm -rf "$tmp"
    echo "BUILD_TOOLCHAIN_FAIL: Android command-line tools SHA-256 mismatch; archive rejected." >&2
    exit 48
  fi
  if ! unzip -q "$tmp/$CMDLINE_ZIP" -d "$tmp/unpacked"; then
    rm -rf "$tmp"
    echo "BUILD_TOOLCHAIN_FAIL: Android command-line tools archive could not be extracted." >&2
    exit 45
  fi
  rm -rf "$TOOLS_DIR"
  mkdir -p "$TOOLS_DIR"
  cp -R "$tmp/unpacked/cmdline-tools/." "$TOOLS_DIR/"
  rm -rf "$tmp"
fi

if need_pkg "$SDK_ROOT/platforms/android-36/android.jar" \
   || need_pkg "$SDK_ROOT/build-tools/36.0.0/aapt2" \
   || need_pkg "$SDK_ROOT/platform-tools/adb"; then
  require_recorded_license_acceptance

  # Keep the parent shell's `set -o pipefail` intact. `yes` is expected to receive
  # SIGPIPE once sdkmanager stops reading; in a subshell without pipefail the
  # pipeline status correctly reflects sdkmanager rather than the producer.
  if ! ( set +o pipefail; yes | "$SDKMANAGER" --sdk_root="$SDK_ROOT" --licenses >/dev/null ); then
    echo "BUILD_TOOLCHAIN_FAIL: Android SDK license acceptance command failed." >&2
    exit 46
  fi

  "$SDKMANAGER" --sdk_root="$SDK_ROOT" \
    "platforms;android-36" \
    "build-tools;36.0.0" \
    "platform-tools"
fi

printf 'ANDROID_SDK_ROOT=%s\n' "$SDK_ROOT"
printf 'ANDROID_HOME=%s\n' "$SDK_ROOT"
"$SDKMANAGER" --version || true
