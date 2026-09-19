#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
PACKAGE="app.lomehakim.sos"
LAUNCHER="app.lomehakim.pilot.LauncherActivity"
EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-emulator}"
STATE="$ROOT/docs/SOS_RC_STATE.json"

fail(){ echo "P5_V2_FAIL: $*" >&2; exit 2; }
ui(){ python3 "$ROOT/tools/ui_smoke.py" "$@"; }
launch_home(){ adb shell am force-stop "$PACKAGE" >/dev/null 2>&1 || true; adb shell am start -W -n "$PACKAGE/$LAUNCHER" >/dev/null; sleep 2; ui wait-text 'לא מחכים לקצה'; }

[ -n "$EVIDENCE" ] || fail "usage: $0 <p4-evidence-dir> [output-dir]"
EVIDENCE="$(cd "$EVIDENCE" && pwd)" || fail "P4 evidence directory missing"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
for cmd in adb python3 sha256sum; do command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"; done
[ -s "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" ] || fail "independent P4 receipt missing"
[ -s "$STATE" ] || fail "RC state missing"

mapfile -t BINDING < <(python3 - "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$STATE" <<'PY'
import json,re,sys
r=json.load(open(sys.argv[1],encoding='utf-8')); s=json.load(open(sys.argv[2],encoding='utf-8'))
if r.get('result')!='PASS' or r.get('kind')!='SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT': raise SystemExit('bad P4 receipt kind/result')
if r.get('promotionEligible') is not True or r.get('independentRetrievalVerified') is not True: raise SystemExit('P4 receipt is not independently promotion eligible')
sha=r.get('sourceSha'); current=(s.get('currentRc') or {}).get('sha')
if not isinstance(sha,str) or re.fullmatch(r'[0-9a-f]{40}',sha) is None or sha!=current: raise SystemExit('P4 receipt/current RC SHA mismatch')
apk=r.get('apk') or {}; name=apk.get('file'); digest=apk.get('sha256')
if not isinstance(name,str) or not name.endswith('.apk'): raise SystemExit('P4 APK filename invalid')
if not isinstance(digest,str) or re.fullmatch(r'[0-9a-f]{64}',digest) is None: raise SystemExit('P4 APK hash invalid')
print(sha); print(name); print(digest)
PY
) || fail "P4 identity binding failed"
[ "${#BINDING[@]}" -eq 3 ] || fail "P4 binding output incomplete"
SOURCE_SHA="${BINDING[0]}"; APK="$EVIDENCE/${BINDING[1]}"; APK_SHA="${BINDING[2]}"
[ -s "$APK" ] || fail "P4 APK missing"
[ "$(sha256sum "$APK" | awk '{print $1}')" = "$APK_SHA" ] || fail "P4 APK bytes/hash mismatch"

adb start-server >/dev/null
if [ -z "${ANDROID_SERIAL:-}" ]; then
  mapfile -t DEVICES < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
  [ "${#DEVICES[@]}" -eq 1 ] || fail "expected exactly one online adb target; found ${#DEVICES[@]}"
  export ANDROID_SERIAL="${DEVICES[0]}"
fi
adb get-state >/dev/null || fail "adb target offline"
[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = "1" ] || fail "P5 requires emulator; physical device is P6"

rm -rf "$OUT"/*
cp "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$OUT/P4_INDEPENDENT_RECEIPT.json"
{
  echo "source_sha=$SOURCE_SHA"; echo "apk_file=$(basename "$APK")"; echo "apk_sha256=$APK_SHA"; echo "android_serial=$ANDROID_SERIAL"; echo "ro.kernel.qemu=1"
  adb shell getprop ro.build.version.release | tr -d '\r' | sed 's/^/android_release=/'
  adb shell getprop ro.build.version.sdk | tr -d '\r' | sed 's/^/android_sdk=/'
  adb shell getprop ro.product.cpu.abi | tr -d '\r' | sed 's/^/device_abi=/'
} > "$OUT/P5_DEVICE.txt"

adb install -r "$APK" > "$OUT/install.txt"
adb shell pm clear "$PACKAGE" >/dev/null
adb logcat -c || true

# Setup through exported launcher + user-visible navigation only.
launch_home
ui tap-text 'עוד עזרה והגדרות'
ui wait-text 'הגדרת SOS בלחיצה אחת'
ui tap-text 'הגדרת SOS בלחיצה אחת'
ui wait-text 'מכינים את הרמזור בזמן רגוע'
ui tap-text 'הזנה ידנית'
ui wait-text 'הוספת אדם'
ui tap-edit 0; adb shell input text SmokeFriend
ui tap-edit 1; adb shell input text 0501234567
ui tap-text 'הוסף'; sleep 1
ui wait-text 'באילו כפתורי רמזור האדם הזה יופיע'
ui tap-text 'שמור'; sleep 1
ui wait-text 'לא מחכים לקצה'
ui wait-text 'משהו מתחיל לעלות'; ui wait-text 'קשה לי עכשיו'; ui wait-text 'צריך עזרה עכשיו'
ui not-text 'פיילוט'

# Persistence after process stop via the public UI path.
launch_home
ui tap-text 'עוד עזרה והגדרות'
ui tap-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
ui wait-text 'אדם אחד מוגדר כאן'

# RED target selection: prove the private target without triggering a send.
launch_home
ui tap-text 'צריך עזרה עכשיו'
ui wait-text 'שלח עזרה ל־SmokeFriend'
ui wait-text 'פעולה אחת תנסה לשלוח SMS ולפתוח WhatsApp לאותו אדם'
ui not-text 'נט״ל'; ui not-text 'נפש אחת'; ui not-text 'ער״ן'

# Permission-denied one-press flow: explicit press may open only user-mediated fallback.
adb shell pm revoke "$PACKAGE" android.permission.SEND_SMS >/dev/null 2>&1 || true
adb logcat -c || true
launch_home
ui tap-text 'צריך עזרה עכשיו'
ui wait-text 'שלח עזרה ל־SmokeFriend'
ui tap-text 'שלח עזרה ל־SmokeFriend'
sleep 2
adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/fallback-logcat.txt" || true
grep -q 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED' "$OUT/fallback-logcat.txt" || fail "permission-denied direct-SMS guard missing"
grep -q 'ONE_PRESS_FALLBACK=SMS_COMPOSER' "$OUT/fallback-logcat.txt" || fail "safe SMS composer fallback missing"
! grep -Eq 'ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK' "$OUT/fallback-logcat.txt" || fail "P5 must not request/report direct SMS"
adb shell dumpsys activity activities > "$OUT/fallback-activity.txt"
grep -Eq 'topResumedActivity=.*(com\.android\.messaging|com\.google\.android\.apps\.messaging|com\.android\.mms|messaging)' "$OUT/fallback-activity.txt" || fail "SMS composer activity not foregrounded after denied SEND_SMS"
adb exec-out screencap -p > "$OUT/fallback-composer.png" || true
echo 'fallback_channel=SMS_COMPOSER' > "$OUT/FALLBACK_CHANNEL.txt"

# Accessibility + permission/crash sanity on same hash-bound APK.
adb shell am force-stop com.android.messaging >/dev/null 2>&1 || true
adb shell cmd uimode night yes >/dev/null 2>&1 || true
adb shell settings put system font_scale 2.0
launch_home
ui wait-text 'משהו מתחיל לעלות'; ui wait-text 'קשה לי עכשיו'; ui wait-text 'צריך עזרה עכשיו'
adb shell uiautomator dump /sdcard/p5-final.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5-final.xml "$OUT/p5-final.xml" >/dev/null 2>&1 || true
adb exec-out screencap -p > "$OUT/p5-final.png" || true
adb shell dumpsys package "$PACKAGE" > "$OUT/package.txt"
adb logcat -d > "$OUT/logcat.txt" || true
adb shell settings put system font_scale 1.0 || true
adb shell cmd uimode night no >/dev/null 2>&1 || true
for forbidden in android.permission.READ_CONTACTS android.permission.READ_SMS android.permission.RECEIVE_SMS android.permission.CALL_PHONE android.permission.ACCESS_FINE_LOCATION android.permission.ACCESS_COARSE_LOCATION android.permission.RECORD_AUDIO android.permission.INTERNET; do
  ! grep -q "$forbidden" "$OUT/package.txt" || fail "unexpected permission: $forbidden"
done
grep -q 'android.permission.SEND_SMS' "$OUT/package.txt" || fail "SEND_SMS declaration missing"
! grep -E 'FATAL EXCEPTION|AndroidRuntime.*app\.lomehakim|ANR in app\.lomehakim' "$OUT/logcat.txt" >/dev/null || fail "fatal crash/ANR detected"

cat > "$OUT/P5_RECEIPT.txt" <<EOF
result=PASS
kind=SOS_P5_EMULATOR_ACCEPTANCE
source_sha=$SOURCE_SHA
apk_sha256=$APK_SHA
p4_receipt=P4_INDEPENDENT_RECEIPT.json
device_class=EMULATOR
install_launch=PASS
private_target_persistence=PASS
red_in_app_target=PASS
permission_denied_safe_fallback=PASS
accessibility_large_dark=PASS
unexpected_sensitive_permissions=ABSENT
fatal_crash=ABSENT
real_sms_sent=0
EOF

echo "P5_V2_PASS source_sha=$SOURCE_SHA apk_sha256=$APK_SHA evidence=$OUT"
