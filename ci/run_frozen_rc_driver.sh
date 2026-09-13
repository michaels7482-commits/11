#!/usr/bin/env bash
set -euo pipefail

TARGET_SHA="${SOS_FROZEN_SOURCE_SHA:-36340774371f33f323adca9f7aa0f19d6baa2284}"
TARGET_REF="${SOS_FROZEN_SOURCE_REF:-build/sos-rc-2026-09-13-36340774371f33f323adca9f7aa0f19d6baa2284}"
DRIVER_ROOT="$(git rev-parse --show-toplevel)"
DRIVER_SHA="$(git rev-parse HEAD)"
WORK="${TMPDIR:-/tmp}/sos-frozen-${TARGET_SHA:0:12}-$$"
OUT="${SOS_DIST_DIR:-$DRIVER_ROOT/dist/codespace}"

cleanup() {
  git -C "$DRIVER_ROOT" worktree remove --force "$WORK" >/dev/null 2>&1 || true
}
trap cleanup EXIT

rm -rf "$OUT" "$WORK"
mkdir -p "$OUT"

git -C "$DRIVER_ROOT" fetch --no-tags origin "+refs/heads/${TARGET_REF}:refs/remotes/origin/${TARGET_REF}"
FETCHED_SHA="$(git -C "$DRIVER_ROOT" rev-parse "refs/remotes/origin/${TARGET_REF}")"
[ "$FETCHED_SHA" = "$TARGET_SHA" ] || {
  echo "FROZEN_DRIVER_FAIL: fetched RC $TARGET_REF resolves to $FETCHED_SHA, expected $TARGET_SHA" >&2
  exit 80
}

git -C "$DRIVER_ROOT" cat-file -e "${TARGET_SHA}^{commit}" || {
  echo "FROZEN_DRIVER_FAIL: target commit $TARGET_SHA is not available after exact RC fetch" >&2
  exit 81
}

git -C "$DRIVER_ROOT" worktree add --detach "$WORK" "$TARGET_SHA"
ACTUAL="$(git -C "$WORK" rev-parse HEAD)"
[ "$ACTUAL" = "$TARGET_SHA" ] || {
  echo "FROZEN_DRIVER_FAIL: worktree HEAD $ACTUAL != target $TARGET_SHA" >&2
  exit 82
}

# Provider variables describe the driver checkout, not the frozen source worktree.
# Clear them, then bind the canonical build to the exact frozen source explicitly.
unset GITHUB_SHA GITHUB_REF_NAME CIRCLE_SHA1 CIRCLE_BRANCH BUILDKITE_COMMIT BUILDKITE_BRANCH
unset CI_COMMIT_SHA CI_COMMIT_REF_NAME CM_COMMIT CM_BRANCH SEMAPHORE_GIT_SHA SEMAPHORE_GIT_BRANCH
unset BUDDY_RUN_COMMIT BUDDY_RUN_BRANCH BUDDY_EXECUTION_REVISION BUDDY_EXECUTION_BRANCH AC_GIT_COMMIT AC_GIT_BRANCH

export SOS_EXPECTED_SOURCE_SHA="$TARGET_SHA"
export SOS_EXPECTED_SOURCE_REF="$TARGET_REF"
export SOS_DIST_DIR="$OUT"
export SOS_VERIFY_REPRODUCIBLE="${SOS_VERIFY_REPRODUCIBLE:-1}"

# Crucial provenance rule: execute the build contract FROM the frozen RC itself.
cd "$WORK"
bash "$WORK/ci/android_candidate_build.sh"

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
grep -Fq "REPRODUCIBILITY_PASS=1" "$OUT/REPRODUCIBILITY.txt" || {
  echo "FROZEN_DRIVER_FAIL: reproducibility proof missing" >&2
  exit 85
}

echo "FROZEN_DRIVER_PASS source_sha=$TARGET_SHA driver_sha=$DRIVER_SHA out=$OUT reproducibility=PASS build_contract=frozen-source"
