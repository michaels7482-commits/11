#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
STATE="$ROOT/docs/SOS_RC_STATE.json"
OUT="${1:-$ROOT/dist/p5-p4-input}"
P5_OUT="${2:-$ROOT/dist/p5-emulator}"

fail() { echo "P5_REMOTE_P4_FAIL: $*" >&2; exit 2; }
for cmd in git python3 sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"
done
[ -s "$STATE" ] || fail "missing RC state: $STATE"

mapfile -t RC < <(python3 - "$STATE" <<'PY'
import json,re,sys
s=json.load(open(sys.argv[1], encoding='utf-8'))
if s.get('schemaVersion') != 3:
    raise SystemExit('unsupported RC state schema')
rc=s.get('currentRc') or {}
ref=rc.get('ref',''); sha=rc.get('sha',''); tree=rc.get('tree','')
if not re.fullmatch(r'build/sos-rc-[0-9-]+-[0-9a-f]{40}', ref):
    raise SystemExit('invalid current RC ref')
if not re.fullmatch(r'[0-9a-f]{40}', sha) or not ref.endswith(sha):
    raise SystemExit('invalid current RC SHA binding')
if not re.fullmatch(r'[0-9a-f]{40}', tree):
    raise SystemExit('invalid current RC tree')
print(ref); print(sha); print(tree)
PY
) || fail "current RC state validation failed"
[ "${#RC[@]}" -eq 3 ] || fail "current RC state output incomplete"
RC_REF="${RC[0]}"; RC_SHA="${RC[1]}"; RC_TREE="${RC[2]}"
ARTIFACT_BRANCH="artifacts/sos-local-p4-$RC_SHA"
EVIDENCE_BRANCH="evidence/sos-p4-independent-$RC_SHA"
ART_REF="refs/remotes/origin/p5-artifact-$$"
EVI_REF="refs/remotes/origin/p5-evidence-$$"

cleanup() {
  code=$?
  set +e
  git update-ref -d "$ART_REF" >/dev/null 2>&1 || true
  git update-ref -d "$EVI_REF" >/dev/null 2>&1 || true
  exit "$code"
}
trap cleanup EXIT

REMOTE_RC="$(git ls-remote --heads origin "refs/heads/$RC_REF")"
[ -n "$REMOTE_RC" ] || fail "current RC branch missing"
[ "${REMOTE_RC%%[[:space:]]*}" = "$RC_SHA" ] || fail "current RC branch SHA mismatch"
git fetch --no-tags origin "$RC_REF" >/dev/null
[ "$(git rev-parse FETCH_HEAD)" = "$RC_SHA" ] || fail "fetched RC SHA mismatch"
[ "$(git rev-parse "${RC_SHA}^{tree}")" = "$RC_TREE" ] || fail "current RC tree mismatch"

ART_REMOTE_BEFORE="$(git ls-remote --heads origin "refs/heads/$ARTIFACT_BRANCH")"
EVI_REMOTE_BEFORE="$(git ls-remote --heads origin "refs/heads/$EVIDENCE_BRANCH")"
[ -n "$ART_REMOTE_BEFORE" ] || fail "P4 artifact branch not present yet: $ARTIFACT_BRANCH"
[ -n "$EVI_REMOTE_BEFORE" ] || fail "P4 independent evidence branch not present yet: $EVIDENCE_BRANCH"
ART_COMMIT="${ART_REMOTE_BEFORE%%[[:space:]]*}"
EVI_COMMIT="${EVI_REMOTE_BEFORE%%[[:space:]]*}"

git fetch --no-tags origin "refs/heads/$ARTIFACT_BRANCH:$ART_REF" >/dev/null
git fetch --no-tags origin "refs/heads/$EVIDENCE_BRANCH:$EVI_REF" >/dev/null
[ "$(git rev-parse "$ART_REF")" = "$ART_COMMIT" ] || fail "artifact branch changed during fetch"
[ "$(git rev-parse "$EVI_REF")" = "$EVI_COMMIT" ] || fail "evidence branch changed during fetch"

rm -rf "$OUT"
mkdir -p "$OUT"
for name in \
  SOS_CURRENT_TEST.apk \
  SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab \
  SOURCE_COMMIT.txt \
  BUILD_STATUS.txt \
  ARTIFACT_VERIFICATION.json \
  SHA256SUMS.txt \
  ARTIFACT_MANIFEST.txt; do
  size="$(git cat-file -s "$ART_REF:$name" 2>/dev/null || true)"
  [[ "$size" =~ ^[1-9][0-9]*$ ]] || fail "missing/empty P4 artifact evidence: $name"
  git show "$ART_REF:$name" > "$OUT/$name"
done

RECEIPT_PATH="evidence/p4/$RC_SHA/P4_INDEPENDENT_RECEIPT.json"
CLOSURE_PATH="evidence/p4/$RC_SHA/P4_CLOSURE.txt"
for spec in "$RECEIPT_PATH" "$CLOSURE_PATH"; do
  size="$(git cat-file -s "$EVI_REF:$spec" 2>/dev/null || true)"
  [[ "$size" =~ ^[1-9][0-9]*$ ]] || fail "missing/empty independent P4 evidence: $spec"
done
git show "$EVI_REF:$RECEIPT_PATH" > "$OUT/P4_INDEPENDENT_RECEIPT.json"
git show "$EVI_REF:$CLOSURE_PATH" > "$OUT/P4_CLOSURE.txt"

python3 - "$OUT" "$RC_SHA" "$RC_TREE" "$ARTIFACT_BRANCH" <<'PY'
import hashlib,json,re,sys
from pathlib import Path
root=Path(sys.argv[1]); sha=sys.argv[2]; tree=sys.argv[3]; branch=sys.argv[4]
receipt=json.loads((root/'P4_INDEPENDENT_RECEIPT.json').read_text(encoding='utf-8'))
if receipt.get('result') != 'PASS' or receipt.get('kind') != 'SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT':
    raise SystemExit('independent receipt is not PASS')
if receipt.get('promotionEligible') is not True or receipt.get('independentRetrievalVerified') is not True:
    raise SystemExit('independent receipt is not promotion eligible')
if receipt.get('sourceSha') != sha or receipt.get('rootTree') != tree:
    raise SystemExit('independent receipt source identity mismatch')
retrieval=receipt.get('retrieval') or {}
if retrieval.get('artifactBranch') != branch or retrieval.get('freshTempMaterialization') is not True:
    raise SystemExit('independent receipt retrieval binding mismatch')
closure={}
for raw in (root/'P4_CLOSURE.txt').read_text(encoding='utf-8').splitlines():
    if '=' in raw:
        k,v=raw.split('=',1); closure[k.strip()]=v.strip()
if closure.get('result') != 'PASS' or closure.get('source_sha') != sha or closure.get('root_tree') != tree:
    raise SystemExit('P4 closure source identity mismatch')
if closure.get('artifact_branch') != branch or closure.get('independent_retrieval') != 'PASS' or closure.get('no_rebuild_substitution') != 'PASS':
    raise SystemExit('P4 closure retrieval contract mismatch')
source=(root/'SOURCE_COMMIT.txt').read_text(encoding='utf-8').strip()
if source != sha:
    raise SystemExit('artifact SOURCE_COMMIT mismatch')
verify=json.loads((root/'ARTIFACT_VERIFICATION.json').read_text(encoding='utf-8'))
apk=root/'SOS_CURRENT_TEST.apk'; aab=root/'SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab'
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for c in iter(lambda:f.read(1024*1024), b''): h.update(c)
    return h.hexdigest()
apk_sha=digest(apk); aab_sha=digest(aab)
if (receipt.get('apk') or {}).get('sha256') != apk_sha:
    raise SystemExit('receipt APK hash mismatch')
if (receipt.get('aab') or {}).get('sha256') != aab_sha:
    raise SystemExit('receipt AAB hash mismatch')
if closure.get('apk_sha256') != apk_sha or closure.get('aab_sha256') != aab_sha:
    raise SystemExit('closure artifact hash mismatch')
if (verify.get('apk') or {}).get('sha256') != apk_sha or (verify.get('aab') or {}).get('sha256') != aab_sha:
    raise SystemExit('artifact verification hash mismatch')
print(f'P5_REMOTE_P4_MATERIALIZE_PASS source_sha={sha} apk_sha256={apk_sha} aab_sha256={aab_sha}')
PY

ART_REMOTE_AFTER="$(git ls-remote --heads origin "refs/heads/$ARTIFACT_BRANCH")"
EVI_REMOTE_AFTER="$(git ls-remote --heads origin "refs/heads/$EVIDENCE_BRANCH")"
[ "$ART_REMOTE_AFTER" = "$ART_REMOTE_BEFORE" ] || fail "artifact branch changed during materialization"
[ "$EVI_REMOTE_AFTER" = "$EVI_REMOTE_BEFORE" ] || fail "evidence branch changed during materialization"

echo "P5_REMOTE_P4_INPUT_READY=$OUT"
exec bash "$ROOT/ci/p5_gate_from_p4.sh" "$OUT" "$P5_OUT"
