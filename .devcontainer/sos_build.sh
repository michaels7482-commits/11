#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="${SOURCE_SHA:0:12}"
DIST="$ROOT/dist/codespace"
BUNDLE="$ROOT/SOS_ANDROID_BUILD_${SHORT_SHA}.zip"
ARTIFACT_BRANCH="artifacts/sos-codespaces-$SOURCE_SHA"

# Codespaces is a build worker only. It must never commit or push generated
# evidence back to the canonical candidate branch, because that would change
# the source HEAD after the build and break exact-SHA release truth.
rm -rf "$DIST"
rm -f "$ROOT"/SOS_ANDROID_BUILD_*.zip

export SOS_DIST_DIR="$DIST"
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-0}"

printf '\n===== Codespaces exact-SHA candidate =====\n'
printf 'source_sha=%s\n' "$SOURCE_SHA"
printf 'artifact_branch=%s\n' "$ARTIFACT_BRANCH"

bash ci/android_candidate_build.sh

# The canonical build script already verifies preflight, artifact identity,
# permissions, signature, 16 KB zip alignment, lint, SHA-256 and source SHA.
python3 -m zipfile -c "$BUNDLE" "$DIST"
test -s "$BUNDLE"

# Publish only verified candidate evidence to an immutable artifact-only branch
# named from the complete source SHA. A stale worker cannot overwrite a newer build.
bash ci/publish_codespaces_artifacts.sh

printf '\nCODESPACES_BUILD_PASS source_sha=%s\n' "$SOURCE_SHA"
printf 'bundle=%s\n' "$BUNDLE"
printf 'artifact_branch=%s\n' "$ARTIFACT_BRANCH"
printf 'Canonical source branch was not mutated by the build.\n'
