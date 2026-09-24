#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! "$PYTHON_BIN" --version >/dev/null 2>&1; then PYTHON_BIN=python; fi
"$PYTHON_BIN" --version >/dev/null 2>&1 || { echo "P6_FAIL: usable Python runtime required" >&2; exit 1; }

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

P5_RECEIPT="${1:-${SOS_P5_RECEIPT:-}}"
P4_APK="${2:-${SOS_P4_APK:-}}"
DIST="${SOS_P6_DIST_DIR:-$ROOT/dist/p6}"
STATE="$ROOT/docs/SOS_RC_STATE.json"
EXPECTED_APP_ID="app.lomehakim.sos"

fail() { echo "P6_FAIL: $*" >&2; exit 1; }
sha256_digest() {
  "$PYTHON_BIN" - "$1" <<'PY'
import hashlib, sys
h=hashlib.sha256()
with open(sys.argv[1], 'rb') as f:
    for c in iter(lambda:f.read(1024*1024), b''): h.update(c)
print(h.hexdigest())
PY
}

[ -n "$P5_RECEIPT" ] || fail "P5 receipt path is required"
[ -s "$P5_RECEIPT" ] || fail "P5 receipt missing/empty: $P5_RECEIPT"
[ -n "$P4_APK" ] || fail "P4 APK path is required"
[ -s "$P4_APK" ] || fail "P4 APK missing/empty: $P4_APK"
[ -s "$STATE" ] || fail "current RC state missing: $STATE"
command -v "$PYTHON_BIN" >/dev/null || fail "usable Python runtime is required"
mkdir -p "$DIST"
rm -f "$DIST"/*
[ -x "$ROOT/ci/p5_receipt_contract_check.sh" ] || fail "P5 receipt contract validator missing"
bash "$ROOT/ci/p5_receipt_contract_check.sh" "$P5_RECEIPT" > "$DIST/P5_RECEIPT_CONTRACT.txt" 2>&1 || {
  cat "$DIST/P5_RECEIPT_CONTRACT.txt" >&2 || true
  fail "P5 receipt contract validation failed"
}


# Identity/binding must fail before any physical-device dependency is required.
# Bind P5 -> exact APK bytes -> current accepted RC source identity so stale P5
# evidence can never be handed to a newer/different physical-device acceptance.
"$PYTHON_BIN" - "$P5_RECEIPT" "$P4_APK" "$STATE" > "$DIST/P5_BINDING.txt" <<'PY'
import hashlib, json, re, sys
receipt_path, apk_path, state_path = sys.argv[1:]
with open(receipt_path, encoding='utf-8') as f:
    r=json.load(f)
with open(state_path, encoding='utf-8') as f:
    s=json.load(f)
if r.get('schemaVersion') != 1 or r.get('kind') != 'SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT':
    raise SystemExit('P5 receipt schema/kind is invalid')
if r.get('result') != 'PASS' or r.get('p5Pass') is not True:
    raise SystemExit('P5 receipt is not PASS')
if r.get('p6Eligible') is not True:
    raise SystemExit('P5 receipt is not P6 eligible')
source=r.get('sourceSha')
if not isinstance(source,str) or re.fullmatch(r'[0-9a-f]{40}', source) is None:
    raise SystemExit('P5 receipt lacks canonical sourceSha binding')
current=(s.get('currentRc') or {}).get('sha')
if not isinstance(current,str) or re.fullmatch(r'[0-9a-f]{40}', current) is None:
    raise SystemExit('current RC source SHA missing/invalid')
if source != current:
    raise SystemExit(f'P5/current-RC source mismatch: {source} != {current}')
expected=r.get('apkSha256')
p4h=r.get('p4ApkSha256')
installed=r.get('installedApkSha256')
for label,value in (('apkSha256', expected), ('p4ApkSha256', p4h), ('installedApkSha256', installed)):
    if not isinstance(value,str) or re.fullmatch(r'[0-9a-f]{64}', value) is None:
        raise SystemExit(f'P5 receipt lacks valid {label} binding')
if not (expected == p4h == installed):
    raise SystemExit('P5 receipt APK identities are not identical')
h=hashlib.sha256()
with open(apk_path,'rb') as f:
    for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
actual=h.hexdigest()
if actual != expected:
    raise SystemExit(f'P5/P4 APK SHA mismatch: expected {expected}, got {actual}')
print(f'p5_receipt={receipt_path}')
print(f'source_sha={source}')
print(f'apk_sha256={actual}')
print('p5_binding=PASS')
print('current_rc_binding=PASS')
PY

# Only after the P5/APK/current-RC trust boundary passes do we require a physical device.
command -v adb >/dev/null || fail "adb is required after P5/APK/current-RC binding PASS"

mapfile -t DEVICES < <(adb devices -l | awk 'NR>1 && $2=="device" {print $1}')
[ "${#DEVICES[@]}" -eq 1 ] || fail "exactly one authorized physical Android device is required; found ${#DEVICES[@]}"
SERIAL="${DEVICES[0]}"

# Fail closed on emulators/ambiguous virtual devices.
QEMU="$(adb -s "$SERIAL" shell getprop ro.kernel.qemu 2>/dev/null | tr -d '\r')"
HARDWARE="$(adb -s "$SERIAL" shell getprop ro.hardware 2>/dev/null | tr -d '\r')"
PRODUCT="$(adb -s "$SERIAL" shell getprop ro.product.device 2>/dev/null | tr -d '\r')"
MODEL="$(adb -s "$SERIAL" shell getprop ro.product.model 2>/dev/null | tr -d '\r')"
[ "$QEMU" != "1" ] || fail "emulator detected (ro.kernel.qemu=1); P6 requires physical Android"
case "${HARDWARE,,} ${PRODUCT,,} ${MODEL,,}" in
  *goldfish*|*ranchu*|*sdk_gphone*|*emulator*) fail "virtual/emulator-like device detected; P6 requires physical Android" ;;
esac

SDK="$(adb -s "$SERIAL" shell getprop ro.build.version.sdk 2>/dev/null | tr -d '\r')"
[ -n "$SDK" ] || fail "unable to read Android SDK level"

# P6 is explicitly SIM/carrier-bound. Require a telephony-capable device and an active SIM state.
PHONE_TYPE="$(adb -s "$SERIAL" shell getprop gsm.current.phone-type 2>/dev/null | tr -d '\r')"
SIM_STATE="$(adb -s "$SERIAL" shell getprop gsm.sim.state 2>/dev/null | tr -d '\r')"
[ -n "$PHONE_TYPE" ] || fail "telephony capability not evidenced"

# Android telephony may remain at LOADED after ICC records are fully loaded rather than
# returning to READY. Treat LOADED as ready-equivalent only when the live modem also
# proves in-service voice/SMS capability; this keeps the physical carrier gate fail-closed.
VOICE_IN_SERVICE=0
SMS_SERVICE_AVAILABLE=0
TELEPHONY_REGISTRY="$(adb -s "$SERIAL" shell dumpsys telephony.registry 2>/dev/null | tr -d '\r')"
grep -q 'mVoiceRegState=0(IN_SERVICE)' <<< "$TELEPHONY_REGISTRY" && VOICE_IN_SERVICE=1 || true
grep -Eq 'availableServices=\[[^]]*SMS' <<< "$TELEPHONY_REGISTRY" && SMS_SERVICE_AVAILABLE=1 || true
case "${SIM_STATE^^}" in
  *READY*) ;;
  *LOADED*)
    [ "$VOICE_IN_SERVICE" -eq 1 ] || fail "SIM LOADED but voice service is not IN_SERVICE"
    [ "$SMS_SERVICE_AVAILABLE" -eq 1 ] || fail "SIM LOADED but SMS service is not available"
    ;;
  *) fail "SIM is not READY/LOADED (observed: ${SIM_STATE:-empty})" ;;
esac

APK_SHA="$(sha256_digest "$P4_APK")"
# Some Android 16 / Play Protect builds can leave the host-side adb install
# command waiting after the package transaction has already completed on-device.
# Bound the installer wait, record its exit status, then fail closed on the
# authoritative installed-byte rehash below. A nonzero/timeout install command
# is never itself promoted to PASS; only exact installed bytes can continue.
set +e
timeout 45s adb -s "$SERIAL" install -r "$P4_APK" 2>&1 | tee "$DIST/ADB_INSTALL.txt"
INSTALL_RC=${PIPESTATUS[0]}
set -e
printf 'adb_install_exit=%s\n' "$INSTALL_RC" > "$DIST/ADB_INSTALL_STATUS.txt"
REMOTE_APK_PATH="$(adb -s "$SERIAL" shell pm path "$EXPECTED_APP_ID" | tr -d '\r' | sed -n 's/^package://p' | head -n 1)"
[ -n "$REMOTE_APK_PATH" ] || fail "package not installed / installed APK path missing"
printf 'package:%s\n' "$REMOTE_APK_PATH" > "$DIST/PACKAGE_PATH.txt"
adb -s "$SERIAL" pull "$REMOTE_APK_PATH" "$DIST/installed-base.apk" > "$DIST/INSTALLED_APK_PULL.txt" 2>&1 || fail "could not pull installed physical-device APK"
INSTALLED_APK_SHA="$(sha256_digest "$DIST/installed-base.apk")"
[ "$INSTALLED_APK_SHA" = "$APK_SHA" ] || fail "physical-device installed APK differs from canonical APK: $INSTALLED_APK_SHA != $APK_SHA"
printf '%s\n' "$INSTALLED_APK_SHA" > "$DIST/INSTALLED_APK_SHA256.txt"

# SEND_SMS is dangerous + hard restricted. P6 must prove that the actual
# installer/device route can make the exact installed app hold it before any
# carrier/SMS acceptance can even be attempted.
INSTALLER_LINE="$(adb -s "$SERIAL" shell pm list packages -i "$EXPECTED_APP_ID" 2>/dev/null | tr -d '\r' | grep -F "package:$EXPECTED_APP_ID" | head -n 1 || true)"
printf '%s\n' "$INSTALLER_LINE" > "$DIST/P6_INSTALLER_IDENTITY.txt"
[ -n "$INSTALLER_LINE" ] || fail "installer identity unavailable for exact installed app"

adb -s "$SERIAL" shell dumpsys package "$EXPECTED_APP_ID" > "$DIST/P6_PACKAGE_BEFORE_SEND_SMS_GRANT.txt" || fail "could not capture package permission state before SEND_SMS grantability probe"

CURRENT_ANDROID_USER="$(adb -s "$SERIAL" shell am get-current-user 2>/dev/null | tr -d '\r' | tail -n 1)"
[[ "$CURRENT_ANDROID_USER" =~ ^[0-9]+$ ]] || fail "could not resolve current Android user for SEND_SMS proof"

# Android 16 no longer exposes `cmd package check-permission` on this device.
# Read the authoritative package permission state from dumpsys instead.
SEND_SMS_BEFORE_LINE="$(grep -F "android.permission.SEND_SMS:" "$DIST/P6_PACKAGE_BEFORE_SEND_SMS_GRANT.txt" | tail -n 1 || true)"
case "$SEND_SMS_BEFORE_LINE" in
  *"granted=true"*) SEND_SMS_BEFORE=granted ;;
  *"granted=false"*) SEND_SMS_BEFORE=denied ;;
  *) SEND_SMS_BEFORE=unknown ;;
esac
printf 'permission=android.permission.SEND_SMS\nandroid_user=%s\nbefore=%s\nbefore_line=%s\n' "$CURRENT_ANDROID_USER" "$SEND_SMS_BEFORE" "$SEND_SMS_BEFORE_LINE" > "$DIST/P6_SEND_SMS_GRANTABILITY.txt"
case "$SEND_SMS_BEFORE" in
  granted)
    printf 'grant_probe=ALREADY_GRANTED\n' >> "$DIST/P6_SEND_SMS_GRANTABILITY.txt"
    ;;
  denied)
    set +e
    GRANT_OUTPUT="$(adb -s "$SERIAL" shell pm grant --user "$CURRENT_ANDROID_USER" "$EXPECTED_APP_ID" android.permission.SEND_SMS 2>&1)"
    GRANT_RC=$?
    set -e
    printf 'grant_probe_exit=%s\ngrant_probe_output=%s\n' "$GRANT_RC" "$GRANT_OUTPUT" >> "$DIST/P6_SEND_SMS_GRANTABILITY.txt"
    [ "$GRANT_RC" -eq 0 ] || fail "SEND_SMS grantability probe failed; hard-restricted installer route is not P6-capable"
    ;;
  *)
    fail "unexpected SEND_SMS permission baseline: $SEND_SMS_BEFORE"
    ;;
esac

adb -s "$SERIAL" shell dumpsys package "$EXPECTED_APP_ID" > "$DIST/P6_PACKAGE_AFTER_SEND_SMS_GRANT.txt" || fail "could not capture package permission state after SEND_SMS grantability probe"
SEND_SMS_AFTER_LINE="$(grep -F "android.permission.SEND_SMS:" "$DIST/P6_PACKAGE_AFTER_SEND_SMS_GRANT.txt" | tail -n 1 || true)"
case "$SEND_SMS_AFTER_LINE" in
  *"granted=true"*) SEND_SMS_AFTER=granted ;;
  *"granted=false"*) SEND_SMS_AFTER=denied ;;
  *) SEND_SMS_AFTER=unknown ;;
esac
printf 'after=%s\nafter_line=%s\n' "$SEND_SMS_AFTER" "$SEND_SMS_AFTER_LINE" >> "$DIST/P6_SEND_SMS_GRANTABILITY.txt"
[ "$SEND_SMS_AFTER" = "granted" ] || fail "SEND_SMS is not actually held after grantability probe"
grep -F "android.permission.SEND_SMS" "$DIST/P6_PACKAGE_AFTER_SEND_SMS_GRANT.txt" > "$DIST/P6_SEND_SMS_PACKAGE_LINES.txt" || true
printf 'installer_identity=PASS\nsend_sms_grantability=PASS\nsend_sms_held=PASS\n' >> "$DIST/P6_SEND_SMS_GRANTABILITY.txt"

# Launch only after installer/grantability/held-state proof. Human-visible/SMS
# carrier acceptance remains a separate explicit physical observation gate.
adb -s "$SERIAL" shell monkey -p "$EXPECTED_APP_ID" -c android.intent.category.LAUNCHER 1 | tee "$DIST/LAUNCH.txt"
sleep 2
adb -s "$SERIAL" logcat -d -t 400 > "$DIST/LOGCAT.txt" || true
if grep -E "FATAL EXCEPTION|Process: ${EXPECTED_APP_ID}.*has died|ANR in ${EXPECTED_APP_ID}" "$DIST/LOGCAT.txt" >/dev/null; then
  fail "crash/ANR evidence found after physical-device launch"
fi

SOURCE_SHA="$("$PYTHON_BIN" - "$P5_RECEIPT" <<'PY'
import json,sys
print(json.load(open(sys.argv[1],encoding='utf-8'))['sourceSha'])
PY
)"
cat > "$DIST/P6_DEVICE_FACTS.txt" <<EOF
serial=$SERIAL
model=$MODEL
product=$PRODUCT
hardware=$HARDWARE
sdk=$SDK
phone_type=$PHONE_TYPE
sim_state=$SIM_STATE
voice_in_service=$VOICE_IN_SERVICE
sms_service_available=$SMS_SERVICE_AVAILABLE
android_user=$CURRENT_ANDROID_USER
source_sha=$SOURCE_SHA
apk_sha256=$APK_SHA
physical_device_gate=PASS
sim_presence_gate=PASS
install_launch_gate=PASS
installer_identity_gate=PASS
send_sms_grantability_gate=PASS
send_sms_held_gate=PASS
p5_current_rc_binding=PASS
EOF

# Do NOT auto-claim carrier/SMS acceptance: it requires an actual physical carrier event/observation.
cat > "$DIST/P6_STATUS.txt" <<EOF
result=PARTIAL_PASS
p6_pass=0
source_sha=$SOURCE_SHA
physical_device_verified=1
sim_ready_verified=1
apk_hash_bound_to_p5=1
p5_source_bound_to_current_rc=1
physical_installed_exact_apk_verified=1
install_launch_verified=1
installer_identity_verified=1
send_sms_grantability_verified=1
send_sms_held_verified=1
carrier_sms_acceptance_verified=0
next_required_gate=PHYSICAL_CARRIER_SMS_ACCEPTANCE
EOF

echo "P6_PARTIAL_PASS source_sha=$SOURCE_SHA physical device + SIM + exact APK install/launch verified; carrier/SMS acceptance still required"
