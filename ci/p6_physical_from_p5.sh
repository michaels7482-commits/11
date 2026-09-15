#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

P5_RECEIPT="${1:-${SOS_P5_RECEIPT:-}}"
P4_APK="${2:-${SOS_P4_APK:-}}"
DIST="${SOS_P6_DIST_DIR:-$ROOT/dist/p6}"
EXPECTED_APP_ID="app.lomehakim.sos"

fail() { echo "P6_FAIL: $*" >&2; exit 1; }
sha256_digest() {
  python3 - "$1" <<'PY'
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
command -v python3 >/dev/null || fail "python3 is required"

mkdir -p "$DIST"
rm -f "$DIST"/*

# Identity/binding must fail before any physical-device dependency is required.
# This keeps the P5→P6 trust boundary independently regression-testable.
python3 - "$P5_RECEIPT" "$P4_APK" > "$DIST/P5_BINDING.txt" <<'PY'
import hashlib, json, re, sys
receipt_path, apk_path = sys.argv[1:]
with open(receipt_path, encoding='utf-8') as f:
    r=json.load(f)
if r.get('result') != 'PASS':
    raise SystemExit('P5 receipt result is not PASS')
if r.get('p5Pass') is not True:
    raise SystemExit('P5 receipt p5Pass is not true')
expected=r.get('apkSha256') or r.get('p4ApkSha256')
if not isinstance(expected,str) or re.fullmatch(r'[0-9a-f]{64}', expected) is None:
    raise SystemExit('P5 receipt lacks canonical APK SHA256 binding')
h=hashlib.sha256()
with open(apk_path,'rb') as f:
    for c in iter(lambda:f.read(1024*1024),b''): h.update(c)
actual=h.hexdigest()
if actual != expected:
    raise SystemExit(f'P5/P4 APK SHA mismatch: expected {expected}, got {actual}')
print(f'p5_receipt={receipt_path}')
print(f'apk_sha256={actual}')
print('p5_binding=PASS')
PY

# Only after the P5/APK trust boundary passes do we require a physical device.
command -v adb >/dev/null || fail "adb is required after P5/APK binding PASS"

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
case "${SIM_STATE^^}" in
  *READY*) ;;
  *) fail "SIM is not READY (observed: ${SIM_STATE:-empty})" ;;
esac

APK_SHA="$(sha256_digest "$P4_APK")"
adb -s "$SERIAL" install -r "$P4_APK" | tee "$DIST/ADB_INSTALL.txt"
adb -s "$SERIAL" shell pm path "$EXPECTED_APP_ID" | tee "$DIST/PACKAGE_PATH.txt" | grep -Fq "package:" || fail "package not installed"

# Launch only. Human-visible/SMS carrier acceptance remains an explicit physical observation gate.
adb -s "$SERIAL" shell monkey -p "$EXPECTED_APP_ID" -c android.intent.category.LAUNCHER 1 | tee "$DIST/LAUNCH.txt"
sleep 2
adb -s "$SERIAL" logcat -d -t 400 > "$DIST/LOGCAT.txt" || true
if grep -E "FATAL EXCEPTION|Process: ${EXPECTED_APP_ID}.*has died|ANR in ${EXPECTED_APP_ID}" "$DIST/LOGCAT.txt" >/dev/null; then
  fail "crash/ANR evidence found after physical-device launch"
fi

cat > "$DIST/P6_DEVICE_FACTS.txt" <<EOF
serial=$SERIAL
model=$MODEL
product=$PRODUCT
hardware=$HARDWARE
sdk=$SDK
phone_type=$PHONE_TYPE
sim_state=$SIM_STATE
apk_sha256=$APK_SHA
physical_device_gate=PASS
sim_presence_gate=PASS
install_launch_gate=PASS
EOF

# Do NOT auto-claim carrier/SMS acceptance: it requires an actual physical carrier event/observation.
cat > "$DIST/P6_STATUS.txt" <<EOF
result=PARTIAL_PASS
p6_pass=0
physical_device_verified=1
sim_ready_verified=1
apk_hash_bound_to_p5=1
install_launch_verified=1
carrier_sms_acceptance_verified=0
next_required_gate=PHYSICAL_CARRIER_SMS_ACCEPTANCE
EOF

echo "P6_PARTIAL_PASS physical device + SIM + exact APK install/launch verified; carrier/SMS acceptance still required"
