#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
EVIDENCE_DIR="${1:-}"
SERIAL="${2:-}"
PKG="app.lomehakim.sos"
EXPECTED_SHA="${SOS_EXPECTED_SOURCE_SHA:-}"
OUT="${EVIDENCE_DIR%/}/P5_NO_SIM"
fail(){ echo "P5_NO_SIM_FAIL: $*" >&2; exit 2; }

[ -d "$EVIDENCE_DIR" ] || fail "P4 evidence dir missing"
[[ "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_SOURCE_SHA full 40-char lowercase SHA is required; historical defaults are forbidden"
SOURCE_SHA="$(tr -d '\r\n' < "$EVIDENCE_DIR/SOURCE_COMMIT.txt")"
[ "$SOURCE_SHA" = "$EXPECTED_SHA" ] || fail "source SHA mismatch"
[ -n "$SERIAL" ] || fail "emulator serial required"
case "$SERIAL" in emulator-*) ;; *) fail "physical target forbidden" ;; esac
export ANDROID_SERIAL="$SERIAL"
[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 ] || fail "target is not emulator"
mkdir -p "$OUT"

SIM_STATE="$(adb shell getprop gsm.sim.state 2>/dev/null | tr -d '\r')"
printf 'sim_state_observed=%s\n' "$SIM_STATE" > "$OUT/environment.txt"
case ",$SIM_STATE," in
  *,READY,*|*,LOADED,*)
    cat > "$OUT/P5_NO_SIM_RECEIPT.txt" <<EOF
result=SKIP
reason=EMULATOR_REPORTS_READY_SIM
source_sha=$SOURCE_SHA
no_sim_or_no_default_sms=UNVERIFIED
sms_sent_by_test=0
EOF
    echo "P5_NO_SIM_SKIP emulator reports ready SIM"
    exit 0
    ;;
esac

# The previous P5 fallback checks may have intentionally left the 45-second
# duplicate guard active. Wait for its documented same-boot expiry instead of
# mutating app data or reaching into private storage.
sleep 46
adb shell pm grant "$PKG" android.permission.SEND_SMS >/dev/null 2>&1 || fail "could not grant SEND_SMS on emulator"
adb logcat -c
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.QuickHelpActivity" >/dev/null
sleep 3
adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/no-sim-logcat.txt" || true
adb shell pm revoke "$PKG" android.permission.SEND_SMS >/dev/null 2>&1 || true

if grep -q 'ONE_PRESS_SMS_DISPATCH_REQUESTED' "$OUT/no-sim-logcat.txt"; then
  cat > "$OUT/P5_NO_SIM_RECEIPT.txt" <<EOF
result=SKIP
reason=EMULATOR_EXPOSED_USABLE_SMS_SUBSCRIPTION
source_sha=$SOURCE_SHA
no_sim_or_no_default_sms=UNVERIFIED
sms_sent_by_test=0
EOF
  echo "P5_NO_SIM_SKIP emulator exposed usable SMS subscription"
  exit 0
fi

grep -Eq 'ONE_PRESS_DIRECT_UNAVAILABLE=(NO_DEFAULT_SMS_SUBSCRIPTION|NO_TELEPHONY_MESSAGING|SUBSCRIPTION_LOOKUP_ERROR)' "$OUT/no-sim-logcat.txt" || fail "safe no-SIM/no-default-subscription oracle missing"
grep -Eq 'ONE_PRESS_FALLBACK=(SMS_COMPOSER|NO_SMS_COMPOSER)' "$OUT/no-sim-logcat.txt" || fail "fallback evidence missing"
cat > "$OUT/P5_NO_SIM_RECEIPT.txt" <<EOF
result=PASS
source_sha=$SOURCE_SHA
no_sim_or_no_default_sms=PASS
sms_dispatch_requested=0
sms_sent_by_test=0
physical_authority=0
EOF

echo "P5_NO_SIM_PASS source_sha=$SOURCE_SHA"
