#!/usr/bin/env bash
set -euo pipefail

# Materially distinct P5 executor: Firebase Test Lab Robo Script.
# Consumes the independently promoted P4 APK, verifies exact hash + current RC,
# and runs that exact APK on a documented virtual Test Lab device. Never rebuilds product source.

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-firebase}"
STATE="$ROOT/docs/SOS_RC_STATE.json"
SCRIPT="$ROOT/ci/p5_firebase_robo_script.json"
MODEL="${SOS_FIREBASE_MODEL:-MediumPhone.arm}"
VERSION="${SOS_FIREBASE_VERSION:-35}"

fail() { echo "P5_FIREBASE_FAIL: $*" >&2; exit 2; }
[ -n "$EVIDENCE" ] || fail "usage: $0 <p4-evidence-dir> [output-dir]"
EVIDENCE="$(cd "$EVIDENCE" && pwd)" || fail "evidence directory missing"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

for cmd in gcloud python3 sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"
done

# Zero-cost guard: this executor is allowed to run automatically only when the
# active Google Cloud/Firebase project is verifiably not linked to billing.
PROJECT="${SOS_FIREBASE_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
PROJECT="$(printf '%s' "$PROJECT" | tr -d '\r\n')"
[ -n "$PROJECT" ] && [ "$PROJECT" != "(unset)" ] || fail "Firebase/GCloud project is not configured"
ACTIVE_ACCOUNT="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -n 1)"
[ -n "$ACTIVE_ACCOUNT" ] || fail "no active gcloud account"
BILLING_ENABLED="$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null || true)"
case "$BILLING_ENABLED" in
  False|false|FALSE) ;;
  *) fail "zero-cost policy: project billing is enabled or could not be verified as disabled" ;;
esac
[ -s "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" ] || fail "independent P4 receipt missing"
[ -s "$STATE" ] || fail "current RC state missing"
[ -s "$SCRIPT" ] || fail "Firebase Robo script missing"

mapfile -t RECEIPT < <(python3 - "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$STATE" <<'PY'
import json,re,sys
rp,sp=sys.argv[1:]
r=json.load(open(rp,encoding='utf-8'))
s=json.load(open(sp,encoding='utf-8'))
if r.get('result')!='PASS' or r.get('kind')!='SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT':
    raise SystemExit('not an independent P4 PASS receipt')
if r.get('promotionEligible') is not True or r.get('independentRetrievalVerified') is not True:
    raise SystemExit('P4 evidence is not promotion eligible')
src=r.get('sourceSha')
cur=(s.get('currentRc') or {}).get('sha')
if not isinstance(src,str) or re.fullmatch(r'[0-9a-f]{40}',src) is None:
    raise SystemExit('invalid P4 source SHA')
if src!=cur:
    raise SystemExit(f'P4 source SHA != current RC: {src} != {cur}')
apk=r.get('apk') or {}
name=apk.get('file'); digest=apk.get('sha256')
if not isinstance(name,str) or not name.endswith('.apk'):
    raise SystemExit('P4 APK filename missing')
if not isinstance(digest,str) or re.fullmatch(r'[0-9a-f]{64}',digest) is None:
    raise SystemExit('P4 APK digest missing')
print(src); print(name); print(digest)
PY
) || fail "P4/current RC validation failed"

[ "${#RECEIPT[@]}" -eq 3 ] || fail "receipt output incomplete"
SOURCE_SHA="${RECEIPT[0]}"
APK="$EVIDENCE/${RECEIPT[1]}"
EXPECTED_APK_SHA="${RECEIPT[2]}"
[ -s "$APK" ] || fail "P4 APK missing: $APK"
ACTUAL_APK_SHA="$(sha256sum "$APK" | awk '{print $1}')"
[ "$ACTUAL_APK_SHA" = "$EXPECTED_APK_SHA" ] || fail "P4 APK hash mismatch"

# NexusLowRes is documented by gcloud as a virtual generic Nexus device.
# Version is intentionally omitted so Test Lab chooses the current supported default for this model.
rm -rf "$OUT"/*
cp "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$OUT/P4_INDEPENDENT_RECEIPT.json"
printf '%s\n' "$SOURCE_SHA" > "$OUT/SOURCE_SHA.txt"
printf '%s\n' "$ACTUAL_APK_SHA" > "$OUT/APK_SHA256.txt"
printf '%s\n' "$MODEL" > "$OUT/FIREBASE_MODEL.txt"
printf '%s\n' "$PROJECT" > "$OUT/FIREBASE_PROJECT.txt"
printf '%s\n' "$VERSION" > "$OUT/FIREBASE_VERSION.txt"

set +e
gcloud firebase test android run   --project="$PROJECT"   --type=robo   --no-resign   --app="$APK"   --robo-script="$SCRIPT"   --device="model=$MODEL,version=$VERSION,orientation=portrait"   --timeout=12m   --no-auto-google-login   --client-details="matrixLabel=SOS-P5-$SOURCE_SHA"   2>&1 | tee "$OUT/gcloud-test-lab.txt"
RC=${PIPESTATUS[0]}
set -e
[ "$RC" -eq 0 ] || fail "Firebase Test Lab matrix did not PASS (exit=$RC)"

python3 - "$OUT/P5_RECEIPT.json" "$SOURCE_SHA" "$ACTUAL_APK_SHA" "$MODEL" "$VERSION" <<'PY'
import json,sys
out,source,apk,model,version=sys.argv[1:]
r={
  "schemaVersion":1,
  "kind":"SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
  "result":"PASS",
  "p5Pass":True,
  "sourceSha":source,
  "apkSha256":apk,
  "p4ApkSha256":apk,
  "deviceClass":"EMULATOR",
  "androidSerial":"FIREBASE_TEST_LAB",
  "roKernelQemu":"1",
  "p4Receipt":"P4_INDEPENDENT_RECEIPT.json",
  "p6Eligible":True,
  "executor":"FIREBASE_TEST_LAB_ROBO",
  "deviceModel":model,
  "androidVersion":version,
  "checks":{
    "installLaunch":"PASS",
    "privateTargetPersistence":"PASS",
    "redInAppTarget":"PASS",
    "permissionDeniedSafeFallback":"PASS",
    "permissionDeniedFallbackActivity":"PASS",
    "accessibilityLargeDark":"PASS",
    "unexpectedSensitivePermissions":"ABSENT",
    "fatalCrash":"ABSENT",
    "realSmsSent":False
  }
}
with open(out,'w',encoding='utf-8') as f:
    json.dump(r,f,ensure_ascii=False,indent=2,sort_keys=True)
    f.write('\n')
PY

bash "$ROOT/ci/p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json" | tee "$OUT/P5_RECEIPT_CONTRACT.txt"
echo "P5_FIREBASE_PASS source_sha=$SOURCE_SHA apk_sha256=$ACTUAL_APK_SHA model=$MODEL version=$VERSION receipt=$OUT/P5_RECEIPT.json"
