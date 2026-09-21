#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

STATE="$ROOT/docs/SOS_RC_STATE.json"
OUT="${1:-$ROOT/dist/release/CANONICAL_P4_BASELINE.apk}"
EXPECTED_SOURCE="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
EXPECTED_APK="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

fail() {
  echo "RELEASE_BASELINE_MATERIALIZE_FAIL: $*" >&2
  exit 2
}

for cmd in git python3 sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"
done
[ -s "$STATE" ] || fail "missing RC state"

mapfile -t META < <(python3 - "$STATE" "$EXPECTED_SOURCE" "$EXPECTED_APK" <<'PY'
import json,re,sys
state=json.load(open(sys.argv[1],encoding="utf-8"))
expected_source=sys.argv[2]; expected_apk=sys.argv[3]
if state.get("schemaVersion") != 3:
    raise SystemExit("unsupported RC state schema")
rc=state.get("currentRc") or {}
source=rc.get("sha","")
apk=rc.get("apkSha256","")
artifact_branch=rc.get("p4ArtifactBranch","")
artifact_commit=rc.get("p4ArtifactCommit","")
evidence_branch=rc.get("p4IndependentEvidenceBranch","")
evidence_commit=rc.get("p4IndependentEvidenceCommit","")
if source != expected_source:
    raise SystemExit("frozen source mismatch")
if apk != expected_apk:
    raise SystemExit("canonical APK mismatch")
for label,value in (("artifact commit",artifact_commit),("evidence commit",evidence_commit)):
    if not re.fullmatch(r"[0-9a-f]{40}",value):
        raise SystemExit(f"invalid {label}")
if artifact_branch != f"artifacts/sos-local-p4-{source}":
    raise SystemExit("artifact branch mismatch")
if evidence_branch != f"evidence/sos-p4-independent-{source}":
    raise SystemExit("evidence branch mismatch")
if rc.get("p4Result") != "PASS" or rc.get("immutable") is not True:
    raise SystemExit("P4 state is not immutable PASS")
print(source)
print(apk)
print(artifact_branch)
print(artifact_commit)
print(evidence_branch)
print(evidence_commit)
PY
) || fail "RC state validation failed"

[ "${#META[@]}" -eq 6 ] || fail "RC metadata incomplete"
SOURCE="${META[0]}"
APK_SHA="${META[1]}"
ART_BRANCH="${META[2]}"
ART_COMMIT="${META[3]}"
EVI_BRANCH="${META[4]}"
EVI_COMMIT="${META[5]}"

ART_REF="refs/remotes/origin/release-baseline-artifact-$$"
EVI_REF="refs/remotes/origin/release-baseline-evidence-$$"
TMP_RECEIPT="$(mktemp)"

cleanup() {
  code=$?
  set +e
  git update-ref -d "$ART_REF" >/dev/null 2>&1 || true
  git update-ref -d "$EVI_REF" >/dev/null 2>&1 || true
  rm -f "$TMP_RECEIPT"
  exit "$code"
}
trap cleanup EXIT

art_remote="$(git ls-remote --heads origin "refs/heads/$ART_BRANCH")"
evi_remote="$(git ls-remote --heads origin "refs/heads/$EVI_BRANCH")"
[ -n "$art_remote" ] || fail "artifact branch missing"
[ -n "$evi_remote" ] || fail "independent evidence branch missing"
[ "${art_remote%%[[:space:]]*}" = "$ART_COMMIT" ] || fail "artifact branch commit mismatch"
[ "${evi_remote%%[[:space:]]*}" = "$EVI_COMMIT" ] || fail "evidence branch commit mismatch"

git fetch --no-tags origin "refs/heads/$ART_BRANCH:$ART_REF" >/dev/null
git fetch --no-tags origin "refs/heads/$EVI_BRANCH:$EVI_REF" >/dev/null
[ "$(git rev-parse "$ART_REF")" = "$ART_COMMIT" ] || fail "fetched artifact commit mismatch"
[ "$(git rev-parse "$EVI_REF")" = "$EVI_COMMIT" ] || fail "fetched evidence commit mismatch"

mkdir -p "$(dirname "$OUT")"
size="$(git cat-file -s "$ART_REF:SOS_CURRENT_TEST.apk" 2>/dev/null || true)"
[[ "$size" =~ ^[1-9][0-9]*$ ]] || fail "canonical APK missing/empty on artifact branch"
git show "$ART_REF:SOS_CURRENT_TEST.apk" > "$OUT"
actual="$(sha256sum "$OUT" | awk '{print $1}')"
[ "$actual" = "$APK_SHA" ] || fail "materialized APK hash mismatch: $actual"

receipt_path="evidence/p4/$SOURCE/P4_INDEPENDENT_RECEIPT.json"
rsize="$(git cat-file -s "$EVI_REF:$receipt_path" 2>/dev/null || true)"
[[ "$rsize" =~ ^[1-9][0-9]*$ ]] || fail "independent P4 receipt missing/empty"
git show "$EVI_REF:$receipt_path" > "$TMP_RECEIPT"

python3 - "$TMP_RECEIPT" "$SOURCE" "$APK_SHA" "$ART_BRANCH" "$ART_COMMIT" <<'PY'
import json,sys
r=json.load(open(sys.argv[1],encoding="utf-8"))
source,apk,branch,commit=sys.argv[2:]
if r.get("kind") != "SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT" or r.get("result") != "PASS":
    raise SystemExit("independent receipt is not PASS")
if r.get("promotionEligible") is not True or r.get("independentRetrievalVerified") is not True:
    raise SystemExit("independent receipt is not promotion eligible")
if r.get("sourceSha") != source:
    raise SystemExit("independent receipt source mismatch")
if (r.get("apk") or {}).get("sha256") != apk:
    raise SystemExit("independent receipt APK mismatch")
retrieval=r.get("retrieval") or {}
if retrieval.get("artifactBranch") != branch:
    raise SystemExit("independent receipt artifact branch mismatch")
recorded=retrieval.get("artifactCommit")
if recorded is not None and recorded != commit:
    raise SystemExit("independent receipt artifact commit mismatch")
PY

art_remote_after="$(git ls-remote --heads origin "refs/heads/$ART_BRANCH")"
evi_remote_after="$(git ls-remote --heads origin "refs/heads/$EVI_BRANCH")"
[ "$art_remote_after" = "$art_remote" ] || fail "artifact branch changed during retrieval"
[ "$evi_remote_after" = "$evi_remote" ] || fail "evidence branch changed during retrieval"

echo "RELEASE_BASELINE_MATERIALIZE_PASS source_sha=$SOURCE apk_sha256=$APK_SHA output=$OUT"
