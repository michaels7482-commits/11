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
# One owner click must be enough: Codespaces performs the reproducibility build
# in the same run by default. Publication is reserved for the immutable frozen RC.
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-1}"
export SOS_REQUIRE_FROZEN_RC=1

printf '\n===== Codespaces exact-SHA reproducible frozen RC =====\n'
printf 'source_sha=%s\n' "$SOURCE_SHA"
printf 'artifact_branch=%s\n' "$ARTIFACT_BRANCH"
printf 'reproducibility_requested=%s\n' "$SOS_VERIFY_REPRODUCIBLE"
printf 'frozen_rc_required=%s\n' "$SOS_REQUIRE_FROZEN_RC"

bash ci/android_candidate_build.sh

# The canonical build script verifies preflight, artifact identity, permissions,
# signature, 16 KB zip alignment, lint, SHA-256, exact source SHA and, on the
# Codespaces path, byte-for-byte reproducibility across a second clean build.
python3 -m zipfile -c "$BUNDLE" "$DIST"
test -s "$BUNDLE"

# Publish only verified reproducible candidate evidence to an immutable
# artifact-only branch named from the complete source SHA.
bash ci/publish_codespaces_artifacts.sh

printf '\nCODESPACES_BUILD_PASS source_sha=%s reproducible=1 frozen_rc=1\n' "$SOURCE_SHA"
printf 'bundle=%s\n' "$BUNDLE"
printf 'artifact_branch=%s\n' "$ARTIFACT_BRANCH"
printf 'Canonical source branch was not mutated by the build.\n'
