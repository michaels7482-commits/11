#!/usr/bin/env bash
set -euo pipefail

TARGET_SHA="${SOS_FROZEN_SOURCE_SHA:-897bfc2e698333cce649ca35eee3652434c64faa}"
TARGET_REF="${SOS_FROZEN_SOURCE_REF:-build/sos-rc-2026-09-13-897bfc2}"
DRIVER_ROOT="$(git rev-parse --show-toplevel)"
DRIVER_SHA="$(git rev-parse HEAD)"
WORK="${TMPDIR:-/tmp}/sos-frozen-${TARGET_SHA:0:12}-$$"
OUT="$DRIVER_ROOT/dist/ci"

cleanup() {
  git -C "$DRIVER_ROOT" worktree remove --force "$WORK" >/dev/null 2>&1 || true
}
trap cleanup EXIT

rm -rf "$OUT" "$WORK"
mkdir -p "$OUT"

git -C "$DRIVER_ROOT" cat-file -e "${TARGET_SHA}^{commit}" || {
  echo "FROZEN_DRIVER_FAIL: target commit $TARGET_SHA is not available in checkout" >&2
  exit 81
}

git -C "$DRIVER_ROOT" worktree add --detach "$WORK" "$TARGET_SHA"
ACTUAL="$(git -C "$WORK" rev-parse HEAD)"
[ "$ACTUAL" = "$TARGET_SHA" ] || {
  echo "FROZEN_DRIVER_FAIL: worktree HEAD $ACTUAL != target $TARGET_SHA" >&2
  exit 82
}

# Provider variables refer to the driver checkout, not the frozen source worktree.
# Clear them and provide the canonical frozen-source contract explicitly.
unset GITHUB_SHA GITHUB_REF_NAME CIRCLE_SHA1 CIRCLE_BRANCH BUILDKITE_COMMIT BUILDKITE_BRANCH
unset CI_COMMIT_SHA CI_COMMIT_REF_NAME CM_COMMIT CM_BRANCH SEMAPHORE_GIT_SHA SEMAPHORE_GIT_BRANCH
unset BUDDY_EXECUTION_REVISION BUDDY_EXECUTION_BRANCH AC_GIT_COMMIT AC_GIT_BRANCH

export SOS_EXPECTED_SOURCE_SHA="$TARGET_SHA"
export SOS_EXPECTED_SOURCE_REF="$TARGET_REF"
export SOS_DIST_DIR="$OUT"

cd "$WORK"
# Use the reviewed current driver entrypoint against the frozen source tree.
bash "$DRIVER_ROOT/ci/android_candidate_build.sh"

printf '%s\n' "$DRIVER_SHA" > "$OUT/BUILD_DRIVER_COMMIT.txt"
printf '%s\n' "$TARGET_SHA" > "$OUT/FROZEN_SOURCE_COMMIT.txt"
printf '%s\n' "$TARGET_REF" > "$OUT/FROZEN_SOURCE_REF.txt"

grep -Fxq "$TARGET_SHA" "$OUT/SOURCE_COMMIT.txt" || {
  echo "FROZEN_DRIVER_FAIL: build evidence SOURCE_COMMIT does not match frozen target" >&2
  exit 83
}
grep -Fq "result=PASS" "$OUT/status.txt" || {
  echo "FROZEN_DRIVER_FAIL: canonical build did not record PASS" >&2
  exit 84
}

echo "FROZEN_DRIVER_PASS source_sha=$TARGET_SHA driver_sha=$DRIVER_SHA"
