#!/usr/bin/env bash
set -euo pipefail

# Controller-only Buildkite bootstrap.
# Resolve and verify the immutable RC on the authenticated host checkout, create
# a self-contained local Git clone at that exact SHA, then mount that clone into
# the pinned Android SDK container. This avoids passing GitHub credentials into
# Docker and avoids any Android SDK license bootstrap on the generic host.

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
CONTROLLER_HEAD="$(git rev-parse HEAD)"
TRUTH_A="$ROOT/docs/EXECUTION_PRIORITY.md"
TRUTH_B="$ROOT/docs/SOS_RELEASE_TRUTH_HE.md"
OUT="$ROOT/dist/buildkite-external"
IMAGE="ghcr.io/redmadrobot/android/android-sdk:36-ndk-26.2.11394342-20260805@sha256:5ba2f1b929d3792784c451ccf05ad48bcd2662d05110ef557d693148e570c6f7"

fail() {
  echo "BUILDKITE_EXACT_RC_FAIL: $*" >&2
  exit 2
}

for cmd in git bash python3 docker sed awk grep; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required host command missing: $cmd"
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
[ -n "$RC_REF" ] && [ -n "$RC_SHA" ] || fail "dual-SoT output incomplete"
[[ "$RC_REF" =~ ^build/sos-rc-[0-9-]+-[0-9a-f]{40}$ ]] || fail "invalid RC ref"
[[ "$RC_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "invalid RC SHA"
case "$RC_REF" in
  *"$RC_SHA") ;;
  *) fail "RC ref is not full-SHA bound" ;;
esac

EXPECTED_RC_SHA="2f7488a33ceea6a96c7137765b267ee82b5de3b7"
EXPECTED_RC_TREE="7ef7ed2ec73c3caf98089e33b71b4ff983acfb5e"
[ "$RC_SHA" = "$EXPECTED_RC_SHA" ] || fail "canonical RC changed; reconcile controller before build"

git fetch --no-tags origin "$RC_REF"
FETCHED_SHA="$(git rev-parse FETCH_HEAD)"
[ "$FETCHED_SHA" = "$RC_SHA" ] || fail "fetched RC mismatch"
REMOTE_LINE="$(git ls-remote --heads origin "refs/heads/$RC_REF")"
[ -n "$REMOTE_LINE" ] || fail "remote RC branch missing"
REMOTE_SHA="$(printf '%s\n' "$REMOTE_LINE" | awk '{print $1}')"
[ "$REMOTE_SHA" = "$RC_SHA" ] || fail "remote RC SHA mismatch"
RC_TREE="$(git rev-parse "${RC_SHA}^{tree}")"
[ "$RC_TREE" = "$EXPECTED_RC_TREE" ] || fail "root tree mismatch"

BUILD_DIR="$ROOT/.tmp-buildkite-exact-${RC_SHA:0:12}-$$"
rm -rf "$OUT" "$BUILD_DIR"
mkdir -p "$OUT"
cleanup() {
  code=$?
  set +e
  rm -rf "$BUILD_DIR"
  exit "$code"
}
trap cleanup EXIT

# Clone from the authenticated local checkout after the exact RC was fetched.
# --no-hardlinks ensures the mounted clone is self-contained for Docker.
git clone --quiet --no-checkout --no-hardlinks "$ROOT" "$BUILD_DIR"
git -C "$BUILD_DIR" checkout --quiet --detach "$RC_SHA"
[ "$(git -C "$BUILD_DIR" rev-parse HEAD)" = "$RC_SHA" ] || fail "local clone SHA mismatch"
[ "$(git -C "$BUILD_DIR" rev-parse 'HEAD^{tree}')" = "$RC_TREE" ] || fail "local clone tree mismatch"
[ -z "$(git -C "$BUILD_DIR" status --porcelain=v1 --untracked-files=all)" ] || fail "local clone is dirty"

# The product build runs only inside the immutable Android-ready image. No SDK
# installation or implicit license acceptance is performed on the host.
docker run --rm \
  -e SOS_VERIFY_REPRODUCIBLE=1 \
  -e SOS_REQUIRE_FROZEN_RC=1 \
  -e SOS_EXPECTED_SOURCE_REF="$RC_REF" \
  -e SOS_EXPECTED_SOURCE_SHA="$RC_SHA" \
  -e SOS_DIST_DIR=/evidence \
  -v "$BUILD_DIR:/workspace" \
  -v "$OUT:/evidence" \
  -w /workspace \
  "$IMAGE" \
  bash -lc 'unset BUILDKITE_COMMIT BUILDKITE_BRANCH; bash ci/android_candidate_build.sh'

[ -s "$OUT/status.txt" ] || fail "canonical status missing"
grep -Fxq 'result=PASS' "$OUT/status.txt" || fail "canonical status is not PASS"
[ "$(tr -d '\r\n' < "$OUT/SOURCE_COMMIT.txt")" = "$RC_SHA" ] || fail "SOURCE_COMMIT mismatch"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$OUT/REPRODUCIBILITY.txt" || fail "reproducibility did not PASS"
python3 - "$OUT/ARTIFACT_VERIFICATION.json" <<'PY'
import json, sys
x=json.load(open(sys.argv[1], encoding='utf-8'))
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
        raise SystemExit(f'BUILDKITE_EXACT_RC_FAIL: {k}={x.get(k)!r}, expected {v!r}')
PY

cat > "$OUT/BUILDKITE_EXECUTOR_RECEIPT.txt" <<EOF
result=PASS
promotion_claimed=0
source_ref=$RC_REF
source_sha=$RC_SHA
root_tree=$RC_TREE
controller_head=$CONTROLLER_HEAD
container_image=$IMAGE
reproducibility=PASS
artifact_verification_schema=3
build_tools_version=36.0.0
zipalign_16kb=PASS
aab_signature_state=UNSIGNED_VERIFIED
play_upload_ready=0
note=Provider artifacts require independent retrieval verification before P4 promotion.
EOF

echo "BUILDKITE_EXACT_RC_BUILD_PASS source_sha=$RC_SHA promotion_claimed=0 output=$OUT"
