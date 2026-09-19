#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
OUT="${1:?P5 output dir required}"
SOURCE_SHA="${2:?source SHA required}"
APK_SHA256="${3:?APK SHA256 required}"
BRANCH="evidence/sos-p5-codespaces-$SOURCE_SHA"
REMOTE="refs/remotes/origin/p5-codespaces-published"
RECEIPT="$OUT/P5_RECEIPT.json"

[ -s "$RECEIPT" ] || { echo 'P5_EVIDENCE_PUBLISH_FAIL: receipt missing' >&2; exit 2; }
bash ci/p5_receipt_contract_check.sh "$RECEIPT" >/dev/null
python3 - "$RECEIPT" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
import json,sys
p,sha,apk=sys.argv[1:]
x=json.load(open(p,encoding='utf-8'))
assert x.get('result')=='PASS' and x.get('p5Pass') is True and x.get('p6Eligible') is True
assert x.get('sourceSha')==sha
assert x.get('apkSha256')==apk and x.get('installedApkSha256')==apk
assert (x.get('checks') or {}).get('realSmsSent') is False
PY

if git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" >/dev/null 2>&1; then
  git fetch --no-tags origin "refs/heads/$BRANCH:$REMOTE" >/dev/null
  TMP_RECEIPT="$(mktemp)"
  trap 'rm -f "$TMP_RECEIPT"' EXIT
  git show "$REMOTE:evidence/p5/$SOURCE_SHA/P5_RECEIPT.json" > "$TMP_RECEIPT"
  bash ci/p5_receipt_contract_check.sh "$TMP_RECEIPT" >/dev/null
  python3 - "$TMP_RECEIPT" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
import json,sys
x=json.load(open(sys.argv[1],encoding='utf-8'))
assert x.get('sourceSha')==sys.argv[2]
assert x.get('apkSha256')==sys.argv[3]
assert x.get('installedApkSha256')==sys.argv[3]
assert x.get('result')=='PASS' and x.get('p6Eligible') is True
PY
  echo "P5_EVIDENCE_ALREADY_EXISTS_VERIFIED branch=$BRANCH"
  exit 0
fi

WT="$(mktemp -d)"
LOCAL="p5-codespaces-evidence-${SOURCE_SHA:0:12}-$$"
cleanup(){
  set +e
  git worktree remove --force "$WT" >/dev/null 2>&1 || true
  git branch -D "$LOCAL" >/dev/null 2>&1 || true
  rm -rf "$WT"
}
trap cleanup EXIT

git worktree add --detach "$WT" HEAD >/dev/null
(
  cd "$WT"
  git switch --orphan "$LOCAL" >/dev/null
  git rm -rf . >/dev/null 2>&1 || true
  git clean -fdx >/dev/null 2>&1 || true
  DEST="evidence/p5/$SOURCE_SHA"
  mkdir -p "$DEST"
  cp -a "$OUT/." "$DEST/"
  rm -f "$DEST/installed-base.apk"
  printf '%s\n' "$SOURCE_SHA" > "$DEST/SOURCE_SHA.txt"
  printf '%s\n' "$APK_SHA256" > "$DEST/CANONICAL_APK_SHA256.txt"
  python3 - "$DEST" <<'PY' > "$DEST/EVIDENCE_SHA256SUMS.txt"
from pathlib import Path
import hashlib,sys
root=Path(sys.argv[1])
for p in sorted(x for x in root.rglob('*') if x.is_file() and x.name!='EVIDENCE_SHA256SUMS.txt'):
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    print(f"{h}  {p.relative_to(root)}")
PY
  cat > "$DEST/EVIDENCE_MANIFEST.txt" <<EOF
kind=SOS_P5_CODESPACES_EVIDENCE
source_sha=$SOURCE_SHA
apk_sha256=$APK_SHA256
p5_pass=1
p6_eligible=1
same_apk=1
real_sms_sent=0
immutable_per_sha=1
EOF
  git add -A
  git -c user.name='SOS Codespaces P5' -c user.email='sos-p5@users.noreply.github.com' commit -m "evidence: P5 Codespaces ${SOURCE_SHA:0:12}" >/dev/null
  git push origin "HEAD:refs/heads/$BRANCH"
)
echo "P5_EVIDENCE_PUBLISH_PASS branch=$BRANCH source_sha=$SOURCE_SHA apk_sha256=$APK_SHA256"
