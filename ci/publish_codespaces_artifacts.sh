#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

SOURCE_SHA="$(git rev-parse HEAD)"
SHORT_SHA="${SOURCE_SHA:0:12}"
DIST="${SOS_DIST_DIR:-$ROOT/dist/codespace}"
ARTIFACT_BRANCH="artifacts/sos-codespaces"

STATUS="$DIST/status.txt"
SOURCE_FILE="$DIST/SOURCE_COMMIT.txt"
SHA_FILE="$DIST/SHA256SUMS.txt"

test -s "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: missing build status" >&2; exit 91; }
test -s "$SOURCE_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: missing SOURCE_COMMIT" >&2; exit 92; }
test -s "$SHA_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: missing SHA256SUMS" >&2; exit 93; }
grep -Fxq "result=PASS" "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: build did not PASS" >&2; exit 94; }
[ "$(tr -d '\r\n' < "$SOURCE_FILE")" = "$SOURCE_SHA" ] || {
  echo "ARTIFACT_PUBLISH_FAIL: evidence SHA is not current source HEAD" >&2
  exit 95
}

APK="$(find "$DIST" -maxdepth 1 -type f -name '*.apk' -print -quit)"
AAB="$(find "$DIST" -maxdepth 1 -type f -name '*.aab' -print -quit)"
test -s "$APK" || { echo "ARTIFACT_PUBLISH_FAIL: candidate APK missing" >&2; exit 96; }
test -s "$AAB" || { echo "ARTIFACT_PUBLISH_FAIL: candidate AAB missing" >&2; exit 97; }

# Verify hashes one more time before crossing the build-worker boundary.
(
  cd "$DIST"
  sha256sum -c "$(basename "$SHA_FILE")"
)

PUBLISH_DIR="$(mktemp -d)"
LOCAL_BRANCH="codespaces-artifacts-${SHORT_SHA}-$$"
cleanup() {
  set +e
  git worktree remove --force "$PUBLISH_DIR" >/dev/null 2>&1 || true
  git branch -D "$LOCAL_BRANCH" >/dev/null 2>&1 || true
  rm -rf "$PUBLISH_DIR"
}
trap cleanup EXIT

git worktree add --detach "$PUBLISH_DIR" "$SOURCE_SHA" >/dev/null
(
  cd "$PUBLISH_DIR"
  git switch --orphan "$LOCAL_BRANCH" >/dev/null
  git rm -rf . >/dev/null 2>&1 || true
  git clean -fdx >/dev/null 2>&1 || true

  cp "$APK" SOS_CURRENT_TEST.apk
  cp "$AAB" SOS_CURRENT_UNSIGNED_TEST.aab
  cp "$SOURCE_FILE" SOURCE_COMMIT.txt
  cp "$SHA_FILE" SHA256SUMS_ORIGINAL.txt
  cp "$STATUS" BUILD_STATUS.txt
  cp "$DIST/README.txt" BUILD_README.txt 2>/dev/null || true
  cp "$DIST/build.log" BUILD_LOG.txt 2>/dev/null || true

  sha256sum SOS_CURRENT_TEST.apk SOS_CURRENT_UNSIGNED_TEST.aab > SHA256SUMS.txt
  cat > ARTIFACT_MANIFEST.txt <<EOF
artifact_branch=$ARTIFACT_BRANCH
source_sha=$SOURCE_SHA
source_short_sha=$SHORT_SHA
apk=SOS_CURRENT_TEST.apk
aab=SOS_CURRENT_UNSIGNED_TEST.aab
kind=candidate-test-evidence
play_upload_ready=0
EOF

  git add -A
  git -c user.name="SOS Codespaces Builder" \
      -c user.email="sos-codespaces@users.noreply.github.com" \
      commit -m "artifact: SOS candidate ${SHORT_SHA}" >/dev/null

  # This is the only permitted push from the Codespaces build path. The branch is
  # artifact-only and deliberately separate from the canonical source branch.
  git push --force origin "HEAD:refs/heads/$ARTIFACT_BRANCH"
)

echo "CODESPACES_ARTIFACT_PUBLISH_PASS source_sha=$SOURCE_SHA branch=$ARTIFACT_BRANCH"
