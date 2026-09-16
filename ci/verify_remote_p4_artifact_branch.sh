#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

EXPECTED_SHA="${SOS_EXPECTED_SOURCE_SHA:-}"
EXPECTED_TREE="${SOS_EXPECTED_ROOT_TREE:-}"
EXPECTED_REF="${SOS_EXPECTED_SOURCE_REF:-}"
ARTIFACT_BRANCH="${1:-artifacts/sos-codespaces-${EXPECTED_SHA:-unset}}"
OUT_RECEIPT="${2:-$ROOT/P4_INDEPENDENT_RECEIPT.json}"
VERIFIER="$ROOT/tools/verify_p4_evidence.py"

fail() {
  echo "REMOTE_P4_VERIFY_FAIL: $*" >&2
  exit 2
}

[[ "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_SOURCE_SHA full 40-char lowercase SHA is required; historical defaults are forbidden"
[[ "$EXPECTED_TREE" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_ROOT_TREE full 40-char lowercase SHA is required; historical defaults are forbidden"
[ -n "$EXPECTED_REF" ] || fail "SOS_EXPECTED_SOURCE_REF frozen RC ref is required"
case "$EXPECTED_REF" in
  build/sos-rc-*"$EXPECTED_SHA") ;;
  *) fail "expected source ref must be an approved build/sos-rc-* ref ending in the full expected SHA" ;;
esac
[[ "$ARTIFACT_BRANCH" =~ ^artifacts/[A-Za-z0-9._/-]+$ ]] || fail "artifact branch name is not allowed"
[ -f "$VERIFIER" ] || fail "missing universal verifier: $VERIFIER"

# Resolve source identity independently from the provider artifact branch.
git fetch --no-tags origin "refs/heads/$EXPECTED_REF" >/dev/null
SOURCE_FETCHED_SHA="$(git rev-parse FETCH_HEAD)"
[ "$SOURCE_FETCHED_SHA" = "$EXPECTED_SHA" ] || fail "remote source SHA mismatch"
SOURCE_TREE="$(git rev-parse "${EXPECTED_SHA}^{tree}")"
[ "$SOURCE_TREE" = "$EXPECTED_TREE" ] || fail "remote source root tree mismatch"

REMOTE_LINE="$(git ls-remote --heads origin "refs/heads/$ARTIFACT_BRANCH")"
[ -n "$REMOTE_LINE" ] || fail "artifact branch does not exist: $ARTIFACT_BRANCH"
REMOTE_ARTIFACT_SHA="$(printf '%s\n' "$REMOTE_LINE" | awk '{print $1}')"
[[ "$REMOTE_ARTIFACT_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "artifact branch did not resolve to a commit SHA"

TMP="$(mktemp -d)"
REMOTE_REF="refs/remotes/origin/sos-p4-verify-$$"
cleanup() {
  code=$?
  set +e
  git update-ref -d "$REMOTE_REF" >/dev/null 2>&1 || true
  rm -rf "$TMP"
  exit "$code"
}
trap cleanup EXIT

git fetch --no-tags origin "refs/heads/$ARTIFACT_BRANCH:$REMOTE_REF" >/dev/null
FETCHED_ARTIFACT_SHA="$(git rev-parse "$REMOTE_REF")"
[ "$FETCHED_ARTIFACT_SHA" = "$REMOTE_ARTIFACT_SHA" ] || fail "artifact branch changed during retrieval"

EVIDENCE="$TMP/evidence"
mkdir -p "$EVIDENCE"
REQUIRED=(
  SOURCE_COMMIT.txt
  BUILD_STATUS.txt
  ARTIFACT_VERIFICATION.json
  APK_BADGING.txt
  APK_SIGNATURE.txt
  ARTIFACT_METADATA.txt
  NATIVE_LIBS_16KB_GATE.txt
  ZIPALIGN_16KB.txt
  REPRODUCIBILITY.txt
  BUILD_LOG.txt
  SHA256SUMS.txt
  SOS_CURRENT_TEST.apk
  SOS_CURRENT_UNSIGNED_VERIFIED_TEST.aab
)
OPTIONAL=(ARTIFACT_MANIFEST.txt BUILD_README.txt)

for name in "${REQUIRED[@]}"; do
  size="$(git cat-file -s "$REMOTE_REF:$name" 2>/dev/null || true)"
  [[ "$size" =~ ^[1-9][0-9]*$ ]] || fail "missing/empty remote evidence: $name"
  git show "$REMOTE_REF:$name" > "$EVIDENCE/$name"
done
for name in "${OPTIONAL[@]}"; do
  if git cat-file -e "$REMOTE_REF:$name" 2>/dev/null; then
    git show "$REMOTE_REF:$name" > "$EVIDENCE/$name"
  fi
done

[ "$(tr -d '\r\n' < "$EVIDENCE/SOURCE_COMMIT.txt")" = "$EXPECTED_SHA" ] || fail "retrieved SOURCE_COMMIT mismatch"
grep -Fxq "source_sha=$EXPECTED_SHA" "$EVIDENCE/BUILD_STATUS.txt" || fail "retrieved BUILD_STATUS source mismatch"
grep -Fxq 'result=PASS' "$EVIDENCE/BUILD_STATUS.txt" || fail "retrieved BUILD_STATUS is not PASS"

if [ -f "$EVIDENCE/ARTIFACT_MANIFEST.txt" ]; then
  grep -Fxq "source_sha=$EXPECTED_SHA" "$EVIDENCE/ARTIFACT_MANIFEST.txt" || fail "artifact manifest source mismatch"
  grep -Fxq 'immutable_per_sha=1' "$EVIDENCE/ARTIFACT_MANIFEST.txt" || fail "artifact manifest is not immutable-per-SHA"
  grep -Fxq 'canonical_outputs=1' "$EVIDENCE/ARTIFACT_MANIFEST.txt" || fail "artifact manifest does not bind canonical outputs"
  grep -Fxq 'reproducibility=PASS' "$EVIDENCE/ARTIFACT_MANIFEST.txt" || fail "artifact manifest reproducibility mismatch"
fi

mkdir -p "$(dirname "$OUT_RECEIPT")"
python3 "$VERIFIER" "$EVIDENCE" --repo "$ROOT" \
  --expected-source-sha "$EXPECTED_SHA" \
  --expected-root-tree "$EXPECTED_TREE" \
  --receipt "$OUT_RECEIPT" \
  --independent-retrieval-verified

python3 - "$OUT_RECEIPT" "$ARTIFACT_BRANCH" "$REMOTE_ARTIFACT_SHA" <<'PY'
import json, sys
from pathlib import Path
p=Path(sys.argv[1]); branch=sys.argv[2]; commit=sys.argv[3]
x=json.loads(p.read_text(encoding='utf-8'))
if x.get('promotionEligible') is not True or x.get('independentRetrievalVerified') is not True:
    raise SystemExit('REMOTE_P4_VERIFY_FAIL: verifier did not produce independent promotion eligibility')
x['retrieval']={
    'transport':'GITHUB_REMOTE_BRANCH',
    'artifactBranch':branch,
    'artifactCommit':commit,
    'freshTempMaterialization':True,
}
p.write_text(json.dumps(x, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
PY

echo "REMOTE_P4_VERIFY_PASS source_sha=$EXPECTED_SHA artifact_branch=$ARTIFACT_BRANCH artifact_commit=$REMOTE_ARTIFACT_SHA independent_retrieval=1 promotion_eligible=1 receipt=$OUT_RECEIPT"
