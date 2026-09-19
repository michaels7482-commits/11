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
DESTREL="evidence/p5/$SOURCE_SHA"

REMOTE_REQUIRED_FILES=(
  P5_RECEIPT.json
  P5_RECEIPT_CONTRACT.txt
  P5_DEVICE.txt
  P5_EXECUTOR_MODE.txt
  INSTALLED_APK_SHA256.txt
  install.txt
  launch.txt
  P5_SEND_SMS_PRECONDITION.txt
  P5_SEND_SMS_PRE_RED.txt
  P5_SEND_SMS_PRE_SEND.txt
  fallback-logcat.txt
  fallback-activity.txt
  P5_EXECUTOR_SMS_HANDLER.txt
  package.txt
  logcat.txt
  SOURCE_SHA.txt
  CANONICAL_APK_SHA256.txt
  EVIDENCE_MANIFEST.txt
  EVIDENCE_SHA256SUMS.txt
)

fail(){ echo "P5_EVIDENCE_PUBLISH_FAIL: $*" >&2; exit 2; }

verify_receipt(){
  local receipt="$1"
  [ -s "$receipt" ] || fail "receipt missing: $receipt"
  bash "$ROOT/ci/p5_receipt_contract_check.sh" "$receipt" >/dev/null
  python3 - "$receipt" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
import json,sys
p,sha,apk=sys.argv[1:]
x=json.load(open(p,encoding='utf-8'))
assert x.get('result')=='PASS' and x.get('p5Pass') is True and x.get('p6Eligible') is True
assert x.get('sourceSha')==sha
assert x.get('apkSha256')==apk and x.get('p4ApkSha256')==apk and x.get('installedApkSha256')==apk
assert (x.get('checks') or {}).get('realSmsSent') is False
PY
}

verify_bundle(){
  local dir="$1"
  for required in "${REMOTE_REQUIRED_FILES[@]}"; do
    [ -s "$dir/$required" ] || fail "evidence bundle missing required nonempty file: $required"
  done
  verify_receipt "$dir/P5_RECEIPT.json"
  python3 - "$dir" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1])
source=sys.argv[2]
apk=sys.argv[3]
required={
'P5_RECEIPT.json','P5_RECEIPT_CONTRACT.txt','P5_DEVICE.txt','P5_EXECUTOR_MODE.txt','INSTALLED_APK_SHA256.txt',
'install.txt','launch.txt','P5_SEND_SMS_PRECONDITION.txt','P5_SEND_SMS_PRE_RED.txt',
'P5_SEND_SMS_PRE_SEND.txt','fallback-logcat.txt','fallback-activity.txt','P5_EXECUTOR_SMS_HANDLER.txt','package.txt','logcat.txt',
'SOURCE_SHA.txt','CANONICAL_APK_SHA256.txt','EVIDENCE_MANIFEST.txt'
}
if (root/'SOURCE_SHA.txt').read_text(encoding='utf-8').strip()!=source:
    raise SystemExit('evidence source SHA mismatch')
if (root/'CANONICAL_APK_SHA256.txt').read_text(encoding='utf-8').strip()!=apk:
    raise SystemExit('canonical APK SHA file mismatch')
if (root/'INSTALLED_APK_SHA256.txt').read_text(encoding='utf-8').strip()!=apk:
    raise SystemExit('installed APK SHA file mismatch')
sms_handler=(root/'P5_EXECUTOR_SMS_HANDLER.txt').read_text(encoding='utf-8',errors='replace')
if 'sms_handler_gate=PASS' not in sms_handler:
    raise SystemExit('SMS handler capability evidence is not PASS')
receipt=json.loads((root/'P5_RECEIPT.json').read_text(encoding='utf-8'))
if receipt.get('sourceSha')!=source or receipt.get('apkSha256')!=apk or receipt.get('installedApkSha256')!=apk:
    raise SystemExit('receipt identity mismatch')
manifest={}
for raw in (root/'EVIDENCE_MANIFEST.txt').read_text(encoding='utf-8').splitlines():
    if '=' in raw:
        k,v=raw.split('=',1); manifest[k]=v
expected={
'kind':'SOS_P5_CODESPACES_EVIDENCE','source_sha':source,'apk_sha256':apk,
'p5_pass':'1','p6_eligible':'1','same_apk':'1','real_sms_sent':'0','immutable_per_sha':'1'
}
for k,v in expected.items():
    if manifest.get(k)!=v: raise SystemExit(f'manifest mismatch {k}: {manifest.get(k)!r} != {v!r}')
seen=set()
for raw in (root/'EVIDENCE_SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
    if not raw.strip(): continue
    parts=raw.split(maxsplit=1)
    if len(parts)!=2: raise SystemExit('malformed evidence SHA256 line')
    digest,rel=parts[0],parts[1].lstrip('* ')
    rp=Path(rel)
    if rp.is_absolute() or '..' in rp.parts: raise SystemExit('unsafe evidence SHA256 path')
    path=root/rp
    if not path.is_file(): raise SystemExit(f'evidence checksum references missing file: {rel}')
    actual=hashlib.sha256(path.read_bytes()).hexdigest()
    if actual!=digest: raise SystemExit(f'evidence checksum mismatch: {rel}')
    seen.add(rel)
missing=required-seen
if missing: raise SystemExit('required evidence files not checksum-bound: '+','.join(sorted(missing)))
print('EVIDENCE_BUNDLE_VERIFIED source_sha='+source+' apk_sha256='+apk)
PY
}

verify_receipt "$RECEIPT"

if git ls-remote --exit-code --heads origin "refs/heads/$BRANCH" >/dev/null 2>&1; then
  git fetch --no-tags origin "+refs/heads/$BRANCH:$REMOTE" >/dev/null
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  git archive "$REMOTE" "$DESTREL" | tar -x -C "$TMP"
  verify_bundle "$TMP/$DESTREL"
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
  DEST="$DESTREL"
  mkdir -p "$DEST"
  cp -a "$OUT/." "$DEST/"
  rm -f "$DEST/installed-base.apk"
  printf '%s\n' "$SOURCE_SHA" > "$DEST/SOURCE_SHA.txt"
  printf '%s\n' "$APK_SHA256" > "$DEST/CANONICAL_APK_SHA256.txt"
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
  python3 - "$DEST" <<'PY' > "$DEST/EVIDENCE_SHA256SUMS.txt"
from pathlib import Path
import hashlib,sys
root=Path(sys.argv[1])
for p in sorted(x for x in root.rglob('*') if x.is_file() and x.name!='EVIDENCE_SHA256SUMS.txt'):
    h=hashlib.sha256(p.read_bytes()).hexdigest()
    print(f"{h}  {p.relative_to(root)}")
PY
  verify_bundle "$DEST"
  git add -A
  git -c user.name='SOS Codespaces P5' -c user.email='sos-p5@users.noreply.github.com' commit -m "evidence: P5 Codespaces ${SOURCE_SHA:0:12}" >/dev/null
  git push origin "HEAD:refs/heads/$BRANCH"
)
echo "P5_EVIDENCE_PUBLISH_PASS branch=$BRANCH source_sha=$SOURCE_SHA apk_sha256=$APK_SHA256"
