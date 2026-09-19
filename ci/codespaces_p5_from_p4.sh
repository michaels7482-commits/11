#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
STATE="$ROOT/docs/SOS_RC_STATE.json"
OUT="$ROOT/dist/p5-codespaces"
P4="$ROOT/dist/p5-codespaces-input"
AVD_NAME=""
IMAGE=""
API_LEVEL=""
ACCEL_MODE=""
BOOT_POLLS=""

fail(){ echo "CODESPACES_P5_FAIL: $*" >&2; exit 1; }
need(){ command -v "$1" >/dev/null 2>&1 || fail "required command missing: $1"; }
for c in git python3 sha256sum sdkmanager avdmanager; do need "$c"; done

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
[ -n "$SDK_ROOT" ] || fail 'ANDROID_SDK_ROOT/ANDROID_HOME is not set'
export ANDROID_HOME="$SDK_ROOT" ANDROID_SDK_ROOT="$SDK_ROOT"
export PATH="$SDK_ROOT/platform-tools:$SDK_ROOT/emulator:$PATH"
LICENSE_FILE="$SDK_ROOT/licenses/android-sdk-license"
[ -s "$LICENSE_FILE" ] || fail "pre-accepted Android SDK license state missing: $LICENSE_FILE"
if ! command -v adb >/dev/null 2>&1 || ! command -v emulator >/dev/null 2>&1; then
  sdkmanager "platform-tools" "emulator"
  export PATH="$SDK_ROOT/platform-tools:$SDK_ROOT/emulator:$PATH"
fi
need adb
need emulator

readarray -t META < <(python3 - "$STATE" <<'PY'
import json,re,sys
s=json.load(open(sys.argv[1],encoding='utf-8'))
if s.get('schemaVersion')!=3 or s.get('status')!='P4_PASS_P5_OPEN': raise SystemExit(2)
r=s.get('currentRc') or {}
vals=[r.get('sha',''),r.get('apkSha256',''),r.get('p4ArtifactBranch',''),r.get('p4IndependentEvidenceBranch','')]
if not re.fullmatch(r'[0-9a-f]{40}',vals[0]): raise SystemExit(3)
if not re.fullmatch(r'[0-9a-f]{64}',vals[1]): raise SystemExit(4)
if r.get('p4Result')!='PASS' or s.get('doNotRebuildForP5') is not True: raise SystemExit(5)
print(*vals,sep='\n')
PY
) || fail 'current RC state is not admissible for P5'
[ "${#META[@]}" -eq 4 ] || fail 'could not resolve P5 metadata'
SOURCE_SHA="${META[0]}"
APK_SHA256="${META[1]}"
ARTIFACT_BRANCH="${META[2]}"
EVIDENCE_BRANCH="${META[3]}"
P4_RECEIPT_REL="evidence/p4/$SOURCE_SHA/P4_INDEPENDENT_RECEIPT.json"

if [ -c /dev/kvm ] && [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
  API_LEVEL="35"
  IMAGE="system-images;android-35;google_apis;x86_64"
  AVD_NAME="sos_p5_codespaces_api35"
  ACCEL_MODE="on"
  BOOT_POLLS="180"
  KVM_AVAILABLE="1"
else
  # Official Android Emulator supports -accel off. Use a lighter API 28 image
  # when Codespaces does not expose nested KVM; P5 is a functional same-APK
  # acceptance gate and the canonical app minSdk is 26.
  API_LEVEL="28"
  IMAGE="system-images;android-28;google_apis;x86_64"
  AVD_NAME="sos_p5_codespaces_api28_sw"
  ACCEL_MODE="off"
  BOOT_POLLS="600"
  KVM_AVAILABLE="0"
fi

rm -rf "$P4" "$OUT"
mkdir -p "$P4" "$OUT"

git fetch --no-tags origin \
  "refs/heads/$ARTIFACT_BRANCH:refs/remotes/origin/p5-codespaces-artifact" \
  "refs/heads/$EVIDENCE_BRANCH:refs/remotes/origin/p5-codespaces-evidence"
git show "refs/remotes/origin/p5-codespaces-artifact:SOS_CURRENT_TEST.apk" > "$P4/SOS_CURRENT_TEST.apk"
git show "refs/remotes/origin/p5-codespaces-evidence:$P4_RECEIPT_REL" > "$P4/P4_INDEPENDENT_RECEIPT.json"

test "$(sha256sum "$P4/SOS_CURRENT_TEST.apk" | awk '{print $1}')" = "$APK_SHA256" || fail 'canonical APK hash mismatch before emulator install'
python3 - "$P4/P4_INDEPENDENT_RECEIPT.json" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
import json,sys
p,sha,apk=sys.argv[1:]
x=json.load(open(p,encoding='utf-8'))
assert x.get('result')=='PASS'
assert x.get('promotionEligible') is True
assert x.get('independentRetrievalVerified') is True
assert x.get('sourceSha')==sha
assert (x.get('apk') or {}).get('sha256')==apk
PY

echo "CODESPACES_P5_INPUT_PASS source_sha=$SOURCE_SHA apk_sha256=$APK_SHA256"

IMAGE_DIR="$SDK_ROOT/system-images/android-$API_LEVEL/google_apis/x86_64"
if [ ! -f "$IMAGE_DIR/package.xml" ]; then
  sdkmanager "$IMAGE"
fi
if ! emulator -list-avds | grep -Fxq "$AVD_NAME"; then
  echo no | avdmanager create avd --force --name "$AVD_NAME" --package "$IMAGE" --device 'pixel_6'
fi

{
  echo "kvm_available=$KVM_AVAILABLE"
  echo "api_level=$API_LEVEL"
  echo "system_image=$IMAGE"
  echo "accel_mode=$ACCEL_MODE"
  echo "avd_name=$AVD_NAME"
} > "$OUT/P5_EXECUTOR_MODE.txt"

adb start-server >/dev/null
EMU_LOG="$OUT/emulator.log"
emulator -avd "$AVD_NAME" -no-window -no-audio -no-boot-anim -no-snapshot -wipe-data -gpu swiftshader_indirect -memory 1536 -accel "$ACCEL_MODE" >"$EMU_LOG" 2>&1 &
EMU_PID=$!
cleanup(){
  set +e
  if [ -n "${ANDROID_SERIAL:-}" ]; then adb -s "$ANDROID_SERIAL" emu kill >/dev/null 2>&1 || true; fi
  kill "$EMU_PID" >/dev/null 2>&1 || true
}
trap cleanup EXIT

SERIAL=''
for _ in $(seq 1 "$BOOT_POLLS"); do
  while read -r candidate state _; do
    [ "$state" = device ] || continue
    qemu="$(adb -s "$candidate" shell getprop ro.kernel.qemu 2>/dev/null | tr -d '\r')"
    boot="$(adb -s "$candidate" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')"
    if [ "$qemu" = 1 ] && [ "$boot" = 1 ]; then SERIAL="$candidate"; break; fi
  done < <(adb devices | tail -n +2)
  [ -n "$SERIAL" ] && break
  kill -0 "$EMU_PID" 2>/dev/null || fail "emulator exited before boot; inspect $EMU_LOG"
  sleep 2
done
[ -n "$SERIAL" ] || fail 'Android emulator did not reach boot_completed=1'
export ANDROID_SERIAL="$SERIAL"

# Executor capability probe: P5 denied-SEND_SMS acceptance requires a real
# SMS composer/handler. Missing messaging capability is an executor failure,
# not product evidence.
SMS_HANDLER_FILE="$OUT/P5_EXECUTOR_SMS_HANDLER.txt"
SMS_RESOLVE="$(adb -s "$ANDROID_SERIAL" shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d sms:0501234567 2>&1 | tr -d '\r' || true)"
SMS_PACKAGES="$(adb -s "$ANDROID_SERIAL" shell pm list packages 2>/dev/null | tr -d '\r' | grep -Ei '(^|\.)(messaging|mms)([.:]|$)|com\.google\.android\.apps\.messaging|com\.android\.messaging|com\.android\.mms' || true)"
{
  echo "intent=android.intent.action.SENDTO"
  echo "uri=sms:0501234567"
  echo "resolved=$SMS_RESOLVE"
  echo "matching_packages_begin"
  printf '%s\n' "$SMS_PACKAGES"
  echo "matching_packages_end"
} > "$SMS_HANDLER_FILE"
if [ -z "$SMS_RESOLVE" ] || grep -Eqi 'No activity found|unable to resolve|ResolverActivity' <<<"$SMS_RESOLVE"; then
  fail "EXECUTOR_CAPABILITY_NO_SMS_HANDLER: SENDTO sms: has no concrete handler; evidence=$SMS_HANDLER_FILE"
fi
if ! grep -Eqi 'com\.google\.android\.apps\.messaging|com\.android\.messaging|com\.android\.mms|messaging|mms' <<<"$SMS_RESOLVE $SMS_PACKAGES"; then
  fail "EXECUTOR_CAPABILITY_NO_SMS_HANDLER: no verified messaging package for P5 composer fallback; evidence=$SMS_HANDLER_FILE"
fi
echo "sms_handler_gate=PASS" >> "$SMS_HANDLER_FILE"

echo "CODESPACES_P5_EMULATOR_READY serial=$ANDROID_SERIAL api=$API_LEVEL accel=$ACCEL_MODE sms_handler=PASS"
bash "$ROOT/ci/p5_emulator_from_p4.sh" "$P4" "$OUT"
test -s "$OUT/P5_RECEIPT.json" || fail 'P5 receipt missing after harness'
bash "$ROOT/ci/p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json"
python3 - "$OUT/P5_RECEIPT.json" "$SOURCE_SHA" "$APK_SHA256" <<'PY'
import json,sys
p,sha,apk=sys.argv[1:]
x=json.load(open(p,encoding='utf-8'))
assert x['result']=='PASS' and x['p5Pass'] is True and x['p6Eligible'] is True
assert x['sourceSha']==sha
assert x['apkSha256']==apk and x['p4ApkSha256']==apk and x['installedApkSha256']==apk
assert x['checks']['realSmsSent'] is False
PY

bash "$ROOT/ci/publish_codespaces_p5_evidence.sh" "$OUT" "$SOURCE_SHA" "$APK_SHA256"
echo "CODESPACES_P5_PASS source_sha=$SOURCE_SHA apk_sha256=$APK_SHA256"
