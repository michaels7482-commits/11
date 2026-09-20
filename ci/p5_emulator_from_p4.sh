#!/usr/bin/env bash
set -euo pipefail

# P5 consumer: accepts only an independently promoted P4 evidence directory,
# verifies the exact APK hash and current RC identity from that receipt, and tests
# that same APK on an Android emulator. It never rebuilds product source and it
# enters internal screens only through the app's exported launcher + real UI taps.

PACKAGE="app.lomehakim.sos"
LAUNCHER_ACTIVITY="app.lomehakim.pilot.LauncherActivity"
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-emulator}"
STATE="$ROOT/docs/SOS_RC_STATE.json"
EXPECTED_SMS_TARGET="+972501234567"
EXPECTED_SMS_MESSAGE="צריך עזרה עכשיו. בבקשה צור/י איתי קשר מיד. קשה לי לדבר."

fail() { echo "P5_FROM_P4_FAIL: $*" >&2; exit 2; }
[ -n "$EVIDENCE" ] || fail "usage: $0 <p4-evidence-dir> [output-dir]"
EVIDENCE="$(cd "$EVIDENCE" && pwd)" || fail "evidence directory missing"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

for cmd in adb python3 sha256sum; do
  command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"
done
[ -s "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" ] || fail "independent P4 receipt missing"
[ -s "$STATE" ] || fail "current RC state missing"

mapfile -t RECEIPT < <(python3 - "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$STATE" <<'PY'
import json, re, sys
receipt_path, state_path = sys.argv[1:]
x=json.load(open(receipt_path, encoding='utf-8'))
s=json.load(open(state_path, encoding='utf-8'))
if x.get('result') != 'PASS' or x.get('kind') != 'SOS_P4_INDEPENDENT_EVIDENCE_RECEIPT':
    raise SystemExit('receipt is not a P4 independent PASS receipt')
if x.get('promotionEligible') is not True or x.get('independentRetrievalVerified') is not True:
    raise SystemExit('receipt is not independently retrievable/promotable')
source=x.get('sourceSha')
if not isinstance(source, str) or re.fullmatch(r'[0-9a-f]{40}', source) is None:
    raise SystemExit('receipt source SHA missing/invalid')
current=(s.get('currentRc') or {}).get('sha')
if not isinstance(current, str) or re.fullmatch(r'[0-9a-f]{40}', current) is None:
    raise SystemExit('current RC SHA missing/invalid')
if source != current:
    raise SystemExit(f'receipt source SHA does not match current RC: {source} != {current}')
apk=x.get('apk') or {}
name=apk.get('file'); digest=apk.get('sha256')
if not isinstance(name, str) or not name.endswith('.apk'):
    raise SystemExit('receipt APK filename missing')
if not isinstance(digest, str) or re.fullmatch(r'[0-9a-f]{64}', digest) is None:
    raise SystemExit('receipt APK SHA256 missing/invalid')
canonical_digest=(s.get('currentRc') or {}).get('apkSha256')
if not isinstance(canonical_digest, str) or re.fullmatch(r'[0-9a-f]{64}', canonical_digest) is None:
    raise SystemExit('current RC APK SHA256 missing/invalid')
if digest != canonical_digest:
    raise SystemExit('receipt APK SHA256 does not match current RC')
print(source)
print(name)
print(digest)
PY
) || fail "P4 receipt/current-RC validation failed"
[ "${#RECEIPT[@]}" -eq 3 ] || fail "P4 receipt output incomplete"
EXPECTED_SHA="${RECEIPT[0]}"
APK="$EVIDENCE/${RECEIPT[1]}"
EXPECTED_APK_SHA="${RECEIPT[2]}"
[ -s "$APK" ] || fail "P4 APK missing: $APK"
ACTUAL_APK_SHA="$(sha256sum "$APK" | awk '{print $1}')"
[ "$ACTUAL_APK_SHA" = "$EXPECTED_APK_SHA" ] || fail "P4 APK hash mismatch"

# Resolve exactly one adb target unless ANDROID_SERIAL was supplied externally.
adb start-server >/dev/null
if [ -z "${ANDROID_SERIAL:-}" ]; then
  mapfile -t DEVICES < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
  [ "${#DEVICES[@]}" -eq 1 ] || fail "expected exactly one online adb target; found ${#DEVICES[@]}"
  export ANDROID_SERIAL="${DEVICES[0]}"
fi
adb get-state >/dev/null || fail "adb target is not online"
QEMU="$(adb shell getprop ro.kernel.qemu | tr -d '\r')"
[ "$QEMU" = "1" ] || fail "P5 requires an emulator; physical device is reserved for P6"
ANDROID_SDK="$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
[ "$ANDROID_SDK" = "35" ] || fail "P5 requires Android 15 / API 35 emulator; found SDK $ANDROID_SDK"

# Resolve the emulator's actual SMS SENDTO handler up front. This prevents a
# product false-negative when a valid image uses a messaging package name we
# did not hardcode. If no handler exists, classify the executor/image before
# exercising the product fallback path.
SMS_HANDLER_COMPONENT="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d smsto:0501234567 2>/dev/null | tr -d '\r' | tail -n 1)"
case "$SMS_HANDLER_COMPONENT" in
  ""|*"No activity found"*|*"unable to resolve"*) fail "P5 executor image has no SMS SENDTO handler; choose a messaging-capable emulator image" ;;
esac
SMS_HANDLER_PACKAGE="${SMS_HANDLER_COMPONENT%%/*}"
[ -n "$SMS_HANDLER_PACKAGE" ] || fail "P5 could not parse SMS handler package from: $SMS_HANDLER_COMPONENT"

rm -rf "$OUT"/*
mkdir -p "$OUT/ui-smoke-debug"
export SOS_UI_SMOKE_DEBUG_DIR="$OUT/ui-smoke-debug"
: "${SOS_UI_SMOKE_TIMEOUT:=20}"
export SOS_UI_SMOKE_TIMEOUT
{
  echo "source_sha=$EXPECTED_SHA"
  echo "apk_file=$(basename "$APK")"
  echo "apk_sha256=$ACTUAL_APK_SHA"
  echo "android_serial=$ANDROID_SERIAL"
  echo "ro.kernel.qemu=$QEMU"
  echo "sms_handler_component=$SMS_HANDLER_COMPONENT"
  echo "sms_handler_package=$SMS_HANDLER_PACKAGE"
  adb shell getprop ro.build.version.release | tr -d '\r' | sed 's/^/android_release=/'
  echo "android_sdk=$ANDROID_SDK"
  adb shell getprop ro.product.cpu.abi | tr -d '\r' | sed 's/^/device_abi=/'
} > "$OUT/P5_DEVICE.txt"
cp "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" "$OUT/P4_INDEPENDENT_RECEIPT.json"

adb install -r "$APK" > "$OUT/install.txt"

# Prove the installed package bytes are the exact promoted APK, not a re-signed
# or patched derivative produced by an executor. pm path is Android's package
# manager query for the installed APK location.
REMOTE_APK_PATH="$(adb shell pm path "$PACKAGE" | tr -d '\r' | sed -n 's/^package://p' | head -n 1)"
[ -n "$REMOTE_APK_PATH" ] || fail "installed APK path missing after adb install"
adb pull "$REMOTE_APK_PATH" "$OUT/installed-base.apk" > "$OUT/installed-apk-pull.txt" 2>&1 || fail "could not pull installed APK for exact-byte verification"
INSTALLED_APK_SHA="$(sha256sum "$OUT/installed-base.apk" | awk '{print $1}')"
[ "$INSTALLED_APK_SHA" = "$EXPECTED_APK_SHA" ] || fail "installed APK bytes differ from promoted P4 APK: $INSTALLED_APK_SHA != $EXPECTED_APK_SHA"
printf '%s\n' "$INSTALLED_APK_SHA" > "$OUT/INSTALLED_APK_SHA256.txt"

adb shell pm clear "$PACKAGE" >/dev/null

# P5 must never depend on ambient runtime-permission state. Force and prove
# SEND_SMS denied before any RED interaction; only P6 may exercise real SMS.
CURRENT_ANDROID_USER="$(adb shell am get-current-user | tr -d '\r' | tail -n 1)"
[[ "$CURRENT_ANDROID_USER" =~ ^[0-9]+$ ]] || fail "could not resolve current Android user"

force_send_sms_denied() {
  local evidence_name="$1"
  adb shell pm revoke "$PACKAGE" android.permission.SEND_SMS >/dev/null 2>&1 || true
  local state
  state="$(adb shell cmd package check-permission android.permission.SEND_SMS "$PACKAGE" "$CURRENT_ANDROID_USER" | tr -d '\r' | tail -n 1)"
  [ "$state" = "denied" ] || fail "SEND_SMS is not proven denied before P5 RED interaction: $state"
  {
    echo "package=$PACKAGE"
    echo "android_user=$CURRENT_ANDROID_USER"
    echo "permission=android.permission.SEND_SMS"
    echo "state=$state"
  } > "$OUT/$evidence_name"
}

force_send_sms_denied "P5_SEND_SMS_PRECONDITION.txt"
adb logcat -c || true

# Enter setup only through the real exported launcher and user-visible navigation.
adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" > "$OUT/launch.txt"
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'הגדרת SOS בלחיצה אחת'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'הגדרת SOS בלחיצה אחת'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'מכינים את הרמזור בזמן רגוע'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'הזנה ידנית'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'הזנה ידנית'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'הוספת אדם'
python3 "$ROOT/tools/ui_smoke.py" tap-edit 0
adb shell input text SmokeFriend
python3 "$ROOT/tools/ui_smoke.py" tap-edit 1
adb shell input text 0501234567
python3 "$ROOT/tools/ui_smoke.py" tap-text 'הוסף'
sleep 1
python3 "$ROOT/tools/ui_smoke.py" wait-text 'באילו כפתורי רמזור האדם הזה יופיע'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'שמור'
sleep 1

python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לחיצה אחת כשאין מילים'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'הרמזור שלך לאנשים שאתה בוחר וסומך עליהם'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
python3 "$ROOT/tools/ui_smoke.py" not-text 'פיילוט'

# Persistence after cold restart, still through exported launcher/UI only.
adb shell am force-stop "$PACKAGE"
adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'אדם אחד מוגדר כאן'

# Verify the selected private target on RED through the real in-app press.
# Reassert denial and clear logs immediately before entering RED so the evidence
# interval cannot inherit a grant or a stale direct-send marker.
force_send_sms_denied "P5_SEND_SMS_PRE_RED.txt"
adb logcat -c || true
adb shell am force-stop "$PACKAGE"
adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'צריך עזרה עכשיו'
sleep 1
python3 "$ROOT/tools/ui_smoke.py" wait-text 'שלח עזרה ל־SmokeFriend'
python3 "$ROOT/tools/ui_smoke.py" not-text 'נט״ל'
python3 "$ROOT/tools/ui_smoke.py" not-text 'נפש אחת'
python3 "$ROOT/tools/ui_smoke.py" not-text 'ער״ן'

# Permission-denied safety path must degrade to prepared SMS composer for the
# exact private target. P5 deliberately does not grant SEND_SMS or attempt a
# direct real-world send; direct SIM/carrier acceptance belongs to P6.
force_send_sms_denied "P5_SEND_SMS_PRE_SEND.txt"
adb logcat -c || true
adb shell am force-stop "$PACKAGE"
adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'צריך עזרה עכשיו'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'שלח עזרה ל־SmokeFriend'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'שלח עזרה ל־SmokeFriend'
sleep 2
adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/fallback-logcat.txt" || true
adb shell dumpsys activity activities > "$OUT/fallback-activity.txt"
grep -q 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED' "$OUT/fallback-logcat.txt" || fail "permission-denied direct-SMS guard missing"
grep -q 'ONE_PRESS_FALLBACK=SMS_COMPOSER' "$OUT/fallback-logcat.txt" || fail "safe SMS composer fallback missing"
if grep -Eq 'ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK' "$OUT/fallback-logcat.txt"; then
  fail "P5 permission-denied path attempted or reported a real direct SMS send"
fi
grep -E 'topResumedActivity|mResumedActivity|SENDTO|sms:' "$OUT/fallback-activity.txt" > "$OUT/fallback-activity-summary.txt" || true
grep -E 'topResumedActivity|mResumedActivity' "$OUT/fallback-activity.txt" | grep -Fq "$SMS_HANDLER_PACKAGE" || fail "resolved SMS composer activity not foregrounded after denied SEND_SMS (expected package: $SMS_HANDLER_PACKAGE)"

# Opening any SMS app is not enough: the user-mediated draft must preserve the
# same canonical RED endpoint and exact message. The synthetic setup target is
# canonicalized from 0501234567 to +972501234567 by the frozen APK.
grep -Eiq 'smsto:(%2[Bb]|\+)972501234567' "$OUT/fallback-activity.txt" || fail "SMS composer intent is not bound to the exact canonical RED target"
python3 "$ROOT/tools/ui_smoke.py" wait-text "$EXPECTED_SMS_MESSAGE"
{
  echo "canonical_target=$EXPECTED_SMS_TARGET"
  echo "message=$EXPECTED_SMS_MESSAGE"
  echo "target_intent=PASS"
  echo "message_prefill=PASS"
  echo "real_sms_sent=0"
} > "$OUT/P5_FALLBACK_IDENTITY.txt"
adb shell uiautomator dump /sdcard/p5-fallback.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5-fallback.xml "$OUT/p5-fallback.xml" >/dev/null 2>&1 || true
adb exec-out screencap -p > "$OUT/p5-fallback.png" || true

# Accessibility sanity on the same hash-bound P4 APK through the public launcher.
adb shell am force-stop "$SMS_HANDLER_PACKAGE" >/dev/null 2>&1 || true
adb shell cmd uimode night yes >/dev/null 2>&1 || fail "could not enable dark mode for accessibility review"
adb shell settings put system font_scale 2.0
FONT_SCALE_OBSERVED="$(adb shell settings get system font_scale | tr -d '\r' | tail -n 1)"
[[ "$FONT_SCALE_OBSERVED" =~ ^2([.]0+)?$ ]] || fail "200% font scale was not actually observed: $FONT_SCALE_OBSERVED"
NIGHT_MODE_OBSERVED="$(adb shell cmd uimode night | tr -d '\r' | tail -n 1)"
echo "$NIGHT_MODE_OBSERVED" | grep -Eiq '^Night mode:[[:space:]]*yes
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
adb shell uiautomator dump /sdcard/p5-final.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5-final.xml "$OUT/p5-final.xml" >/dev/null 2>&1 || true
adb exec-out screencap -p > "$OUT/p5-final.png" || true
adb shell dumpsys package "$PACKAGE" > "$OUT/package.txt"
adb logcat -b all -d > "$OUT/logcat.txt" || true
adb shell settings put system font_scale 1.0 || true
adb shell cmd uimode night no >/dev/null 2>&1 || true

! grep -q 'android.permission.READ_CONTACTS' "$OUT/package.txt" || fail "unexpected READ_CONTACTS"
! grep -q 'android.permission.READ_SMS' "$OUT/package.txt" || fail "unexpected READ_SMS"
! grep -q 'android.permission.RECEIVE_SMS' "$OUT/package.txt" || fail "unexpected RECEIVE_SMS"
! grep -q 'android.permission.CALL_PHONE' "$OUT/package.txt" || fail "unexpected CALL_PHONE"
! grep -q 'android.permission.ACCESS_FINE_LOCATION' "$OUT/package.txt" || fail "unexpected fine location"
for permission in INTERNET ACCESS_COARSE_LOCATION ACCESS_BACKGROUND_LOCATION RECORD_AUDIO POST_NOTIFICATIONS; do
  ! grep -Fq "android.permission.$permission" "$OUT/package.txt" || fail "unexpected $permission"
done
grep -q 'android.permission.SEND_SMS' "$OUT/package.txt" || fail "SEND_SMS declaration missing"
if grep -E 'FATAL EXCEPTION|AndroidRuntime.*app\.lomehakim' "$OUT/logcat.txt" >/dev/null; then
  fail "fatal app crash detected"
fi
if grep -Ei 'ANR in app\.lomehakim\.sos|am_anr.*app\.lomehakim\.sos|Input dispatching timed out.*app\.lomehakim\.sos' "$OUT/logcat.txt" >/dev/null; then
  fail "app ANR detected"
fi

python3 - "$OUT/P5_RECEIPT.json" "$EXPECTED_SHA" "$ACTUAL_APK_SHA" "$INSTALLED_APK_SHA" "$ANDROID_SERIAL" "$QEMU" "$ANDROID_SDK" "$FONT_SCALE_OBSERVED" "$NIGHT_MODE_OBSERVED" <<'PY'
import json, sys
out, source_sha, apk_sha256, installed_apk_sha256, serial, qemu, android_sdk, font_scale, night_mode = sys.argv[1:]
receipt = {
    "schemaVersion": 1,
    "kind": "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
    "result": "PASS",
    "p5Pass": True,
    "sourceSha": source_sha,
    "apkSha256": apk_sha256,
    "p4ApkSha256": apk_sha256,
    "installedApkSha256": installed_apk_sha256,
    "deviceClass": "EMULATOR",
    "androidSerial": serial,
    "roKernelQemu": qemu,
    "androidSdk": int(android_sdk),
    "fontScaleObserved": float(font_scale),
    "nightModeObserved": night_mode,
    "p4Receipt": "P4_INDEPENDENT_RECEIPT.json",
    "p6Eligible": True,
    "checks": {
        "installLaunch": "PASS",
        "installedExactApk": "PASS",
        "privateTargetPersistence": "PASS",
        "redInAppTarget": "PASS",
        "permissionDeniedSafeFallback": "PASS",
        "permissionDeniedFallbackActivity": "PASS",
        "permissionDeniedFallbackExactTargetMessage": "PASS",
        "accessibilityLargeDark": "PASS",
        "unexpectedSensitivePermissions": "ABSENT",
        "fatalCrash": "ABSENT",
        "anr": "ABSENT",
        "realSmsSent": False
    }
}
with open(out, "w", encoding="utf-8") as f:
    json.dump(receipt, f, ensure_ascii=False, indent=2, sort_keys=True)
    f.write("\n")
PY

bash "$ROOT/ci/p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json" | tee "$OUT/P5_RECEIPT_CONTRACT.txt"

echo "P5_FROM_P4_PASS source_sha=$EXPECTED_SHA apk_sha256=$ACTUAL_APK_SHA receipt=$OUT/P5_RECEIPT.json evidence=$OUT"
 || fail "dark mode was not actually observed: $NIGHT_MODE_OBSERVED"
{
  echo "font_scale=$FONT_SCALE_OBSERVED"
  echo "night_mode=$NIGHT_MODE_OBSERVED"
} > "$OUT/P5_VISUAL_STATE.txt"
adb shell am force-stop "$PACKAGE"
adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
sleep 3
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
adb shell uiautomator dump /sdcard/p5-final.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5-final.xml "$OUT/p5-final.xml" >/dev/null 2>&1 || true
adb exec-out screencap -p > "$OUT/p5-final.png" || true
adb shell dumpsys package "$PACKAGE" > "$OUT/package.txt"
adb logcat -b all -d > "$OUT/logcat.txt" || true
adb shell settings put system font_scale 1.0 || true
adb shell cmd uimode night no >/dev/null 2>&1 || true

! grep -q 'android.permission.READ_CONTACTS' "$OUT/package.txt" || fail "unexpected READ_CONTACTS"
! grep -q 'android.permission.READ_SMS' "$OUT/package.txt" || fail "unexpected READ_SMS"
! grep -q 'android.permission.RECEIVE_SMS' "$OUT/package.txt" || fail "unexpected RECEIVE_SMS"
! grep -q 'android.permission.CALL_PHONE' "$OUT/package.txt" || fail "unexpected CALL_PHONE"
! grep -q 'android.permission.ACCESS_FINE_LOCATION' "$OUT/package.txt" || fail "unexpected fine location"
for permission in INTERNET ACCESS_COARSE_LOCATION ACCESS_BACKGROUND_LOCATION RECORD_AUDIO POST_NOTIFICATIONS; do
  ! grep -Fq "android.permission.$permission" "$OUT/package.txt" || fail "unexpected $permission"
done
grep -q 'android.permission.SEND_SMS' "$OUT/package.txt" || fail "SEND_SMS declaration missing"
if grep -E 'FATAL EXCEPTION|AndroidRuntime.*app\.lomehakim' "$OUT/logcat.txt" >/dev/null; then
  fail "fatal app crash detected"
fi
if grep -Ei 'ANR in app\.lomehakim\.sos|am_anr.*app\.lomehakim\.sos|Input dispatching timed out.*app\.lomehakim\.sos' "$OUT/logcat.txt" >/dev/null; then
  fail "app ANR detected"
fi

python3 - "$OUT/P5_RECEIPT.json" "$EXPECTED_SHA" "$ACTUAL_APK_SHA" "$INSTALLED_APK_SHA" "$ANDROID_SERIAL" "$QEMU" "$ANDROID_SDK" <<'PY'
import json, sys
out, source_sha, apk_sha256, installed_apk_sha256, serial, qemu, android_sdk = sys.argv[1:]
receipt = {
    "schemaVersion": 1,
    "kind": "SOS_P5_EMULATOR_ACCEPTANCE_RECEIPT",
    "result": "PASS",
    "p5Pass": True,
    "sourceSha": source_sha,
    "apkSha256": apk_sha256,
    "p4ApkSha256": apk_sha256,
    "installedApkSha256": installed_apk_sha256,
    "deviceClass": "EMULATOR",
    "androidSerial": serial,
    "roKernelQemu": qemu,
    "androidSdk": int(android_sdk),
    "p4Receipt": "P4_INDEPENDENT_RECEIPT.json",
    "p6Eligible": True,
    "checks": {
        "installLaunch": "PASS",
        "installedExactApk": "PASS",
        "privateTargetPersistence": "PASS",
        "redInAppTarget": "PASS",
        "permissionDeniedSafeFallback": "PASS",
        "permissionDeniedFallbackActivity": "PASS",
        "permissionDeniedFallbackExactTargetMessage": "PASS",
        "accessibilityLargeDark": "PASS",
        "unexpectedSensitivePermissions": "ABSENT",
        "fatalCrash": "ABSENT",
        "anr": "ABSENT",
        "realSmsSent": False
    }
}
with open(out, "w", encoding="utf-8") as f:
    json.dump(receipt, f, ensure_ascii=False, indent=2, sort_keys=True)
    f.write("\n")
PY

bash "$ROOT/ci/p5_receipt_contract_check.sh" "$OUT/P5_RECEIPT.json" | tee "$OUT/P5_RECEIPT_CONTRACT.txt"

echo "P5_FROM_P4_PASS source_sha=$EXPECTED_SHA apk_sha256=$ACTUAL_APK_SHA receipt=$OUT/P5_RECEIPT.json evidence=$OUT"
