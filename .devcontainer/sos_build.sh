#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

DRIVER_SHA="$(git rev-parse HEAD)"
TARGET_SHA="897bfc2e698333cce649ca35eee3652434c64faa"
SHORT_SHA="${TARGET_SHA:0:12}"
DIST="$ROOT/dist/codespace"
BUNDLE="$ROOT/SOS_ANDROID_BUILD_${SHORT_SHA}.zip"

rm -rf "$DIST"
rm -f "$ROOT"/SOS_ANDROID_BUILD_*.zip

export SOS_DIST_DIR="$DIST"
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-0}"
export SOS_FROZEN_SOURCE_SHA="$TARGET_SHA"
export SOS_FROZEN_SOURCE_REF="build/sos-rc-2026-09-13-897bfc2"

printf '\n===== Codespaces frozen SOS candidate =====\n'
printf 'driver_sha=%s\n' "$DRIVER_SHA"
printf 'frozen_source_sha=%s\n' "$TARGET_SHA"

bash ci/run_frozen_rc_driver.sh

python3 -m zipfile -c "$BUNDLE" "$DIST"
test -s "$BUNDLE"

bash ci/publish_frozen_driver_artifacts.sh

printf '\nCODESPACES_BUILD_PASS source_sha=%s driver_sha=%s\n' "$TARGET_SHA" "$DRIVER_SHA"
printf 'bundle=%s\n' "$BUNDLE"
printf 'artifact_branch=artifacts/sos-codespaces\n'
printf 'Canonical source and frozen source branches were not mutated by the build.\n'
