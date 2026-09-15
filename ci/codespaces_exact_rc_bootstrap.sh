#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
CONTROLLER_HEAD="$(git rev-parse HEAD)"
OUT_ROOT="${HOME}/LO_MEHAKIM_SOS_OUTPUT"
LOG_ROOT="${OUT_ROOT}/codespaces-bootstrap"
mkdir -p "$LOG_ROOT"
LOG="$LOG_ROOT/bootstrap.log"
exec > >(tee -a "$LOG") 2>&1

fail() {
  echo "CODESPACES_P4_FAIL: $*" >&2
  exit 2
}

need() {
  command -v "$1" >/dev/null 2>&1 || fail "required command missing: $1"
}

need git
need bash
need python3
need curl
need unzip
need java

echo "===== SOS Codespaces autonomous exact-RC bootstrap ====="
echo "controller_head=$CONTROLLER_HEAD"
echo "workspace=$ROOT"
java -version
python3 --version

# Mechanical interlock: no executor may select an RC while the management state says
# REFREEZE_REQUIRED/REJECTED. Static candidate validation can still run independently.
python3 "$ROOT/tools/check_sos_rc_state.py" --require-frozen || fail "RC gate is not FROZEN_ACCEPTED"

TRUTH_A="$ROOT/docs/EXECUTION_PRIORITY.md"
TRUTH_B="$ROOT/docs/SOS_RELEASE_TRUTH_HE.md"
[ -s "$TRUTH_A" ] || fail "missing truth file: $TRUTH_A"
[ -s "$TRUTH_B" ] || fail "missing truth file: $TRUTH_B"

readarray -t RC_DATA < <(python3 - "$TRUTH_A" "$TRUTH_B" <<'PY'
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
)
[ "${#RC_DATA[@]}" -eq 2 ] || fail "dual-SoT RC resolution failed"
RC_REF="${RC_DATA[0]}"
RC_SHA="${RC_DATA[1]}"
[[ "$RC_REF" =~ ^build/sos-rc-[0-9-]+-[0-9a-f]{40}$ ]] || fail "invalid RC ref"
[[ "$RC_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "invalid RC SHA"
[[ "$RC_REF" == *"$RC_SHA" ]] || fail "RC ref is not bound to RC SHA"
python3 "$ROOT/tools/check_sos_rc_state.py" --require-frozen --expected-ref "$RC_REF" --expected-sha "$RC_SHA" \
  || fail "RC state and truth docs disagree"

echo "rc_ref=$RC_REF"
echo "rc_sha=$RC_SHA"

git fetch --no-tags origin "$RC_REF"
FETCHED_SHA="$(git rev-parse FETCH_HEAD)"
[ "$FETCHED_SHA" = "$RC_SHA" ] || fail "fetched RC mismatch: $FETCHED_SHA != $RC_SHA"
REMOTE_LINE="$(git ls-remote --heads origin "refs/heads/$RC_REF")"
[ -n "$REMOTE_LINE" ] || fail "remote RC branch not found"
REMOTE_SHA="${REMOTE_LINE%%[[:space:]]*}"
[ "$REMOTE_SHA" = "$RC_SHA" ] || fail "remote RC mismatch: $REMOTE_SHA != $RC_SHA"
RC_TREE="$(git rev-parse "${RC_SHA}^{tree}")"
echo "rc_tree=$RC_TREE"

WT="/tmp/sos-codespaces-${RC_SHA:0:12}"
if [ -e "$WT" ]; then
  git worktree remove --force "$WT" >/dev/null 2>&1 || true
  rm -rf "$WT"
fi
git worktree add --detach "$WT" "$RC_SHA"

OUT="$OUT_ROOT/$RC_SHA"
mkdir -p "$OUT"
STATUS="$OUT/CODESPACES_BOOTSTRAP_STATUS.txt"
DIST="$WT/dist/ci"
cleanup() {
  code=$?
  set +e
  {
    echo "controller_head=$CONTROLLER_HEAD"
    echo "source_ref=$RC_REF"
    echo "source_sha=$RC_SHA"
    echo "root_tree=$RC_TREE"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"

  if [ "$code" -ne 0 ]; then
    # Failure publication is diagnostic only. It never contains partial APK/AAB,
    # never promotes P4, and failure to publish cannot mask the original error.
    bash "$ROOT/ci/publish_codespaces_failure_evidence.sh" \
      "$RC_REF" "$RC_SHA" "$RC_TREE" "$CONTROLLER_HEAD" "$code" \
      "$WT" "$DIST" "$LOG" "$STATUS" \
      || echo "CODESPACES_FAILURE_EVIDENCE_PUBLISH_WARNING: original exit=$code"
  fi

  git -C "$ROOT" worktree remove --force "$WT" >/dev/null 2>&1 || true
  exit "$code"
}
trap cleanup EXIT

export SOS_VERIFY_REPRODUCIBLE=1
export SOS_REQUIRE_FROZEN_RC=1
export SOS_EXPECTED_SOURCE_REF="$RC_REF"
export SOS_EXPECTED_SOURCE_SHA="$RC_SHA"
export SOS_DIST_DIR="$DIST"

echo "===== canonical P4 build on detached exact RC ====="
cd "$WT"
bash ci/android_candidate_build.sh

[ -s "$DIST/status.txt" ] || fail "status.txt missing"
grep -Fxq 'result=PASS' "$DIST/status.txt" || fail "canonical build status is not PASS"
[ -s "$DIST/SOURCE_COMMIT.txt" ] || fail "SOURCE_COMMIT missing"
[ "$(tr -d '\r\n' < "$DIST/SOURCE_COMMIT.txt")" = "$RC_SHA" ] || fail "SOURCE_COMMIT mismatch"
[ -s "$DIST/REPRODUCIBILITY.txt" ] || fail "reproducibility evidence missing"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$DIST/REPRODUCIBILITY.txt" || fail "reproducibility did not PASS"
[ -s "$DIST/ARTIFACT_VERIFICATION.json" ] || fail "artifact verification evidence missing"
python3 - "$DIST/ARTIFACT_VERIFICATION.json" <<'PY'
import json, sys
x=json.load(open(sys.argv[1], encoding='utf-8'))
expected={
  'result':'PASS',
  'schemaVersion':3,
  'buildToolsVersion':'36.0.0',
  'zipalign16k':'PASS',
  'aabSignatureState':'UNSIGNED_VERIFIED',
}
for k,v in expected.items():
    if x.get(k) != v:
        raise SystemExit(f'ARTIFACT_VERIFICATION mismatch {k}: {x.get(k)!r} != {v!r}')
if x.get('playUploadReady') not in (False, 0):
    raise SystemExit('playUploadReady must be false for structural test AAB')
PY

# Publish only after the exact-RC build and independent evidence checks pass.
# The publisher runs from the detached frozen-RC worktree, so its SOURCE_SHA is
# the product RC, never the mutable controller branch. Publication is immutable
# per full source SHA and idempotent on identical verified bytes.
echo "===== publish immutable exact-RC artifact evidence ====="
(
  cd "$WT"
  export SOS_DIST_DIR="$DIST"
  bash ci/publish_codespaces_artifacts.sh
)

rm -rf "$OUT"
mkdir -p "$OUT"
cp -a "$DIST/." "$OUT/"
[ -s "$OUT/status.txt" ] || fail "evidence copy failed"
[ -s "$OUT/SHA256SUMS.txt" ] || fail "artifact hashes missing after copy"

echo "CODESPACES_P4_PASS=1"
echo "CODESPACES_P4_OUTPUT=$OUT"
echo "CODESPACES_P4_ARTIFACT_BRANCH=artifacts/sos-codespaces-$RC_SHA"
