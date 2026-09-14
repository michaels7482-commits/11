#!/usr/bin/env bash
set -euo pipefail

# Controller-only external executor bootstrap.
# It never builds the mutable controller as product. It resolves the dual SoT,
# verifies the immutable remote RC, creates a detached exact-RC worktree and
# runs the canonical build script from that RC. Evidence is copied to the
# controller workspace only so the external CI provider can collect artifacts.
# Keep this compatible with macOS system Bash 3.2 as well as modern Linux Bash.

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
CONTROLLER_HEAD="$(git rev-parse HEAD)"
TRUTH_A="$ROOT/docs/EXECUTION_PRIORITY.md"
TRUTH_B="$ROOT/docs/SOS_RELEASE_TRUTH_HE.md"
OUT="$ROOT/dist/external-ci"

fail() {
  echo "EXTERNAL_EXACT_RC_FAIL: $*" >&2
  exit 2
}

for cmd in git bash python3 java unzip curl; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"
done
[ -s "$TRUTH_A" ] || fail "missing truth file: $TRUTH_A"
[ -s "$TRUTH_B" ] || fail "missing truth file: $TRUTH_B"

RC_OUTPUT="$(python3 - "$TRUTH_A" "$TRUTH_B" <<'PY'
import re, sys
vals=[]
for p in sys.argv[1:]:
    text=open(p, encoding='utf-8').read()
    m=re.search(r'(build/sos-rc-[0-9-]+-([0-9a-f]{40}))', text)
    if not m:
        raise SystemExit(2)
    vals.append((m.group(1), m.group(2)))
if vals[0] != vals[1]:
    raise SystemExit(3)
print(vals[0][0])
print(vals[0][1])
PY
)" || fail "dual-SoT RC resolution failed"
RC_REF="$(printf '%s\n' "$RC_OUTPUT" | sed -n '1p')"
RC_SHA="$(printf '%s\n' "$RC_OUTPUT" | sed -n '2p')"
[ -n "$RC_REF" ] && [ -n "$RC_SHA" ] || fail "dual-SoT RC output incomplete"
[[ "$RC_REF" =~ ^build/sos-rc-[0-9-]+-[0-9a-f]{40}$ ]] || fail "invalid RC ref"
[[ "$RC_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "invalid RC SHA"
case "$RC_REF" in
  *"$RC_SHA") ;;
  *) fail "RC ref is not full-SHA bound" ;;
esac

# Current frozen target has an independently established root tree. Keep this
# extra invariant fail-closed; update controller-only orchestration when the
# canonical RC is explicitly replaced, never mutate the current frozen RC.
EXPECTED_RC_SHA="2f7488a33ceea6a96c7137765b267ee82b5de3b7"
EXPECTED_RC_TREE="7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e"
[ "$RC_SHA" = "$EXPECTED_RC_SHA" ] || fail "dual-SoT target changed; controller bootstrap requires reconciliation"

git fetch --no-tags origin "$RC_REF"
FETCHED_SHA="$(git rev-parse FETCH_HEAD)"
[ "$FETCHED_SHA" = "$RC_SHA" ] || fail "fetched SHA mismatch: $FETCHED_SHA != $RC_SHA"
REMOTE_LINE="$(git ls-remote --heads origin "refs/heads/$RC_REF")"
[ -n "$REMOTE_LINE" ] || fail "remote frozen RC ref not found"
REMOTE_SHA="$(printf '%s\n' "$REMOTE_LINE" | awk '{print $1}')"
[ "$REMOTE_SHA" = "$RC_SHA" ] || fail "remote SHA mismatch: $REMOTE_SHA != $RC_SHA"
RC_TREE="$(git rev-parse "${RC_SHA}^{tree}")"
[ "$RC_TREE" = "$EXPECTED_RC_TREE" ] || fail "root tree mismatch: $RC_TREE != $EXPECTED_RC_TREE"

WT="/tmp/sos-external-${RC_SHA:0:12}-$$"
rm -rf "$OUT" "$WT"
mkdir -p "$OUT"
cleanup() {
  code=$?
  set +e
  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
  rm -rf "$WT"
  exit "$code"
}
trap cleanup EXIT

git worktree add --detach "$WT" "$RC_SHA" >/dev/null
[ "$(git -C "$WT" rev-parse HEAD)" = "$RC_SHA" ] || fail "detached worktree SHA mismatch"
[ "$(git -C "$WT" rev-parse 'HEAD^{tree}')" = "$RC_TREE" ] || fail "detached worktree tree mismatch"
[ -z "$(git -C "$WT" status --porcelain=v1 --untracked-files=all)" ] || fail "detached worktree is dirty"

export SOS_VERIFY_REPRODUCIBLE=1
export SOS_REQUIRE_FROZEN_RC=1
export SOS_EXPECTED_SOURCE_REF="$RC_REF"
export SOS_EXPECTED_SOURCE_SHA="$RC_SHA"
export SOS_DIST_DIR="$OUT"

# The outer CI provider checked out the controller, so its commit/ref variables
# describe the controller rather than the detached product RC. Remove only those
# provider identity variables for the inner canonical build; exact identity is
# instead supplied explicitly above and independently checked against origin.
unset GITHUB_SHA GITHUB_REF_NAME || true
unset CIRCLE_SHA1 CIRCLE_BRANCH || true
unset BUILDKITE_COMMIT BUILDKITE_BRANCH || true
unset CI_COMMIT_SHA CI_COMMIT_REF_NAME || true
unset CM_COMMIT CM_BRANCH || true
unset AC_GIT_COMMIT AC_GIT_BRANCH || true
unset SEMAPHORE_GIT_SHA SEMAPHORE_GIT_BRANCH || true
unset BUDDY_RUN_COMMIT BUDDY_EXECUTION_REVISION BUDDY_RUN_BRANCH BUDDY_EXECUTION_BRANCH || true

cd "$WT"
bash ci/android_candidate_build.sh

[ -s "$OUT/status.txt" ] || fail "canonical status missing"
grep -Fxq 'result=PASS' "$OUT/status.txt" || fail "canonical status is not PASS"
[ "$(tr -d '\r\n' < "$OUT/SOURCE_COMMIT.txt")" = "$RC_SHA" ] || fail "SOURCE_COMMIT mismatch"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$OUT/REPRODUCIBILITY.txt" || fail "reproducibility did not PASS"
python3 - "$OUT/ARTIFACT_VERIFICATION.json" "$RC_SHA" "$RC_TREE" "$CONTROLLER_HEAD" <<'PY'
import json, sys
p, sha, tree, controller = sys.argv[1:]
x=json.load(open(p, encoding='utf-8'))
expected={
    'result':'PASS',
    'schemaVersion':3,
    'buildToolsVersion':'36.0.0',
    'zipalign16k':'PASS',
    'aabSignatureState':'UNSIGNED_VERIFIED',
    'playUploadReady':False,
}
for k,v in expected.items():
    if x.get(k) != v:
        raise SystemExit(f'EXTERNAL_EXACT_RC_FAIL: {k}={x.get(k)!r}, expected {v!r}')
print(f'EXTERNAL_EXACT_RC_VERIFICATION_PASS source_sha={sha} root_tree={tree} controller_head={controller}')
PY

cat > "$OUT/EXTERNAL_EXECUTOR_RECEIPT.txt" <<EOF
result=PASS
promotion_claimed=0
source_ref=$RC_REF
source_sha=$RC_SHA
root_tree=$RC_TREE
controller_head=$CONTROLLER_HEAD
reproducibility=PASS
artifact_verification_schema=3
build_tools_version=36.0.0
zipalign_16kb=PASS
aab_signature_state=UNSIGNED_VERIFIED
play_upload_ready=0
note=Provider artifact must still be retrieved and independently verified before P4 promotion.
EOF

echo "EXTERNAL_EXACT_RC_BUILD_PASS source_sha=$RC_SHA output=$OUT promotion_claimed=0"
