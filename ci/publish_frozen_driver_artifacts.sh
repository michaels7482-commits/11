#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

DRIVER_SHA="$(git rev-parse HEAD)"
EXPECTED_SOURCE_SHA="${SOS_FROZEN_SOURCE_SHA:-36340774371f33f323adca9f7aa0f19d6baa2284}"
EXPECTED_SOURCE_REF="${SOS_FROZEN_SOURCE_REF:-build/sos-rc-2026-09-13-36340774371f33f323adca9f7aa0f19d6baa2284}"
SHORT_SHA="${EXPECTED_SOURCE_SHA:0:12}"
DIST="${SOS_DIST_DIR:-$ROOT/dist/codespace}"
ARTIFACT_BRANCH="artifacts/sos-codespaces-${EXPECTED_SOURCE_SHA}"

STATUS="$DIST/status.txt"
SOURCE_FILE="$DIST/SOURCE_COMMIT.txt"
SHA_FILE="$DIST/SHA256SUMS.txt"
REPRO_FILE="$DIST/REPRODUCIBILITY.txt"

test -s "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: missing build status" >&2; exit 91; }
test -s "$SOURCE_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: missing SOURCE_COMMIT" >&2; exit 92; }
test -s "$SHA_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: missing SHA256SUMS" >&2; exit 93; }
test -s "$REPRO_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: missing reproducibility evidence" >&2; exit 99; }
grep -Fxq "result=PASS" "$STATUS" || { echo "ARTIFACT_PUBLISH_FAIL: build did not PASS" >&2; exit 94; }
grep -Fq "REPRODUCIBILITY_PASS=1" "$REPRO_FILE" || { echo "ARTIFACT_PUBLISH_FAIL: reproducibility did not PASS" >&2; exit 100; }
ACTUAL_SOURCE="$(tr -d '\r\n' < "$SOURCE_FILE")"
[ "$ACTUAL_SOURCE" = "$EXPECTED_SOURCE_SHA" ] || {
  echo "ARTIFACT_PUBLISH_FAIL: evidence source $ACTUAL_SOURCE != frozen target $EXPECTED_SOURCE_SHA" >&2
  exit 95
}

APK="$(find "$DIST" -maxdepth 1 -type f -name '*.apk' -print -quit)"
AAB="$(find "$DIST" -maxdepth 1 -type f -name '*.aab' -print -quit)"
test -s "$APK" || { echo "ARTIFACT_PUBLISH_FAIL: candidate APK missing" >&2; exit 96; }
test -s "$AAB" || { echo "ARTIFACT_PUBLISH_FAIL: candidate AAB missing" >&2; exit 97; }
(
  cd "$DIST"
  sha256sum -c "$(basename "$SHA_FILE")"
)

PUBLISH_DIR="$(mktemp -d)"
LOCAL_BRANCH="codespaces-frozen-${SHORT_SHA}-$$"
cleanup() {
  set +e
  git worktree remove --force "$PUBLISH_DIR" >/dev/null 2>&1 || true
  git branch -D "$LOCAL_BRANCH" >/dev/null 2>&1 || true
  rm -rf "$PUBLISH_DIR"
}
trap cleanup EXIT

git cat-file -e "${EXPECTED_SOURCE_SHA}^{commit}" || {
  echo "ARTIFACT_PUBLISH_FAIL: frozen source commit unavailable in checkout" >&2
  exit 98
}
git worktree add --detach "$PUBLISH_DIR" "$EXPECTED_SOURCE_SHA" >/dev/null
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
  cp "$REPRO_FILE" REPRODUCIBILITY.txt
  cp "$DIST/README.txt" BUILD_README.txt 2>/dev/null || true
  cp "$DIST/build.log" BUILD_LOG.txt 2>/dev/null || true
  printf '%s\n' "$DRIVER_SHA" > BUILD_DRIVER_COMMIT.txt
  printf '%s\n' "$EXPECTED_SOURCE_REF" > FROZEN_SOURCE_REF.txt

  sha256sum SOS_CURRENT_TEST.apk SOS_CURRENT_UNSIGNED_TEST.aab > SHA256SUMS.txt
  cat > ARTIFACT_MANIFEST.txt <<EOF
artifact_branch=$ARTIFACT_BRANCH
source_sha=$EXPECTED_SOURCE_SHA
source_short_sha=$SHORT_SHA
source_ref=$EXPECTED_SOURCE_REF
build_driver_sha=$DRIVER_SHA
apk=SOS_CURRENT_TEST.apk
aab=SOS_CURRENT_UNSIGNED_TEST.aab
kind=frozen-candidate-test-evidence
reproducibility=PASS
play_upload_ready=0
EOF

  git add -A
  git -c user.name="SOS Codespaces Builder" \
      -c user.email="sos-codespaces@users.noreply.github.com" \
      commit -m "artifact: SOS frozen candidate ${SHORT_SHA}" >/dev/null
  git push --force origin "HEAD:refs/heads/$ARTIFACT_BRANCH"
)

echo "CODESPACES_ARTIFACT_PUBLISH_PASS source_sha=$EXPECTED_SOURCE_SHA driver_sha=$DRIVER_SHA branch=$ARTIFACT_BRANCH"
