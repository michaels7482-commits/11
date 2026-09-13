#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

DRIVER_SHA="$(git rev-parse HEAD)"
TARGET_SHA="6268bffef46153f6d8f4009362098e48e9ff97bd"
TARGET_REF="build/sos-rc-2026-09-13-6268bff"
SHORT_SHA="${TARGET_SHA:0:12}"
DIST="$ROOT/dist/codespace"
BUNDLE="$ROOT/SOS_ANDROID_BUILD_${SHORT_SHA}.zip"

rm -rf "$DIST"
rm -f "$ROOT"/SOS_ANDROID_BUILD_*.zip

export SOS_DIST_DIR="$DIST"
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-0}"
export SOS_FROZEN_SOURCE_SHA="$TARGET_SHA"
export SOS_FROZEN_SOURCE_REF="$TARGET_REF"

printf '\n===== Codespaces frozen SOS candidate =====\n'
printf 'driver_sha=%s\n' "$DRIVER_SHA"
printf 'frozen_source_sha=%s\n' "$TARGET_SHA"
printf 'frozen_source_ref=%s\n' "$TARGET_REF"

bash ci/run_frozen_rc_driver.sh

python3 -m zipfile -c "$BUNDLE" "$DIST"
test -s "$BUNDLE"

bash ci/publish_frozen_driver_artifacts.sh

printf '\nCODESPACES_BUILD_PASS source_sha=%s driver_sha=%s\n' "$TARGET_SHA" "$DRIVER_SHA"
printf 'bundle=%s\n' "$BUNDLE"
printf 'artifact_branch=artifacts/sos-codespaces\n'
printf 'Canonical source and frozen RC branches were not mutated by the build.\n'
