#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

DRIVER_SHA="$(git rev-parse HEAD)"
TARGET_SHA="36340774371f33f323adca9f7aa0f19d6baa2284"
TARGET_REF="build/sos-rc-2026-09-13-36340774371f33f323adca9f7aa0f19d6baa2284"
SHORT_SHA="${TARGET_SHA:0:12}"
DIST="$ROOT/dist/codespace"
BUNDLE="$ROOT/SOS_ANDROID_BUILD_${SHORT_SHA}.zip"

rm -rf "$DIST"
rm -f "$ROOT"/SOS_ANDROID_BUILD_*.zip

export SOS_DIST_DIR="$DIST"
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-1}"
export SOS_FROZEN_SOURCE_SHA="$TARGET_SHA"
export SOS_FROZEN_SOURCE_REF="$TARGET_REF"

printf '\n===== Codespaces frozen SOS candidate =====\n'
printf 'driver_sha=%s\n' "$DRIVER_SHA"
printf 'frozen_source_sha=%s\n' "$TARGET_SHA"
printf 'frozen_source_ref=%s\n' "$TARGET_REF"
printf 'artifact_dir=%s\n' "$DIST"

bash ci/run_frozen_rc_driver.sh

test -s "$DIST/status.txt" || { echo "CODESPACES_BUILD_FAIL: missing status.txt in $DIST" >&2; exit 101; }
test -s "$DIST/SOURCE_COMMIT.txt" || { echo "CODESPACES_BUILD_FAIL: missing SOURCE_COMMIT.txt in $DIST" >&2; exit 102; }
test -s "$DIST/SHA256SUMS.txt" || { echo "CODESPACES_BUILD_FAIL: missing SHA256SUMS.txt in $DIST" >&2; exit 103; }
test -s "$DIST/REPRODUCIBILITY.txt" || { echo "CODESPACES_BUILD_FAIL: missing reproducibility evidence" >&2; exit 109; }
grep -Fxq "result=PASS" "$DIST/status.txt" || { echo "CODESPACES_BUILD_FAIL: canonical build did not record PASS" >&2; exit 104; }
grep -Fxq "$TARGET_SHA" "$DIST/SOURCE_COMMIT.txt" || { echo "CODESPACES_BUILD_FAIL: evidence source mismatch" >&2; exit 105; }
grep -Fq "REPRODUCIBILITY_PASS=1" "$DIST/REPRODUCIBILITY.txt" || { echo "CODESPACES_BUILD_FAIL: reproducibility proof missing" >&2; exit 110; }
APK="$(find "$DIST" -maxdepth 1 -type f -name '*.apk' -print -quit)"
AAB="$(find "$DIST" -maxdepth 1 -type f -name '*.aab' -print -quit)"
test -s "$APK" || { echo "CODESPACES_BUILD_FAIL: APK missing from canonical artifact directory" >&2; exit 106; }
test -s "$AAB" || { echo "CODESPACES_BUILD_FAIL: AAB missing from canonical artifact directory" >&2; exit 107; }
(
  cd "$DIST"
  sha256sum -c SHA256SUMS.txt
)

python3 -m zipfile -c "$BUNDLE" "$DIST"
test -s "$BUNDLE" || { echo "CODESPACES_BUILD_FAIL: evidence bundle was not created" >&2; exit 108; }

bash ci/publish_frozen_driver_artifacts.sh

printf '\nCODESPACES_BUILD_PASS source_sha=%s driver_sha=%s\n' "$TARGET_SHA" "$DRIVER_SHA"
printf 'bundle=%s\n' "$BUNDLE"
printf 'artifact_branch=artifacts/sos-codespaces-%s\n' "$TARGET_SHA"
printf 'Canonical source and frozen RC branches were not mutated by the build.\n'
