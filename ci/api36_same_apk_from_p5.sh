#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
P5_DIR="$1"
APK="$2"
OUT="$3"
if [ -z "$OUT" ]; then OUT="$ROOT/dist/api36"; fi
PACKAGE="app.lomehakim.sos"
LAUNCHER_ACTIVITY="app.lomehakim.pilot.LauncherActivity"
SOURCE_SHA="af6f71cc14e8721022f0e1aa442d11b9b4d52223"
APK_SHA="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"

fail(){ echo "API36_FAIL: $*" >&2; exit 2; }
sha256_file(){ sha256sum "$1" | awk '{print $1}'; }

[ -d "$P5_DIR" ] || fail "P5 evidence dir missing: $P5_DIR"
[ -s "$APK" ] || fail "exact APK missing: $APK"
for cmd in adb python3 sha256sum git; do command -v "$cmd" >/dev/null 2>&1 || fail "required command missing: $cmd"; done
P5_RECEIPT="$P5_DIR/P5_RECEIPT.json"
[ -s "$P5_RECEIPT" ] || fail "P5 receipt missing"
bash "$ROOT/ci/p5_receipt_contract_check.sh" "$P5_RECEIPT" || fail "canonical P5 prerequisite rejected"
git diff --quiet "$SOURCE_SHA" -- app/src app/build.gradle || fail "product tree drifted from frozen RC"
ACTUAL_APK_SHA="$(sha256_file "$APK")"
[ "$ACTUAL_APK_SHA" = "$APK_SHA" ] || fail "APK differs from frozen canonical APK"
P5_RECEIPT_SHA="$(sha256_file "$P5_RECEIPT")"

mkdir -p "$OUT"
rm -rf "$OUT"/*
OUT="$(cd "$OUT" && pwd)"

P5_COPY="$OUT/p5-prerequisite"
mkdir -p "$P5_COPY"
for name in P5_RECEIPT.json P5_VISUAL_REVIEW.json p5-final.png p5-final.xml p5-fallback.png p5-fallback.xml P5_VISUAL_STATE.txt; do
  [ -s "$P5_DIR/$name" ] || fail "P5 prerequisite sidecar missing: $name"
  cp "$P5_DIR/$name" "$P5_COPY/$name"
done
bash "$ROOT/ci/p5_receipt_contract_check.sh" "$P5_COPY/P5_RECEIPT.json" || fail "copied P5 prerequisite bundle rejected"
P5_RECEIPT="$P5_COPY/P5_RECEIPT.json"
P5_RECEIPT_SHA="$(sha256_file "$P5_RECEIPT")"

adb start-server >/dev/null
if [ -n "${ANDROID_SERIAL:-}" ]; then
  adb devices | awk -v serial="$ANDROID_SERIAL" 'NR>1 && $1==serial && $2=="device" {found=1} END {exit(found?0:1)}' \
    || fail "requested Android serial is not online: $ANDROID_SERIAL"
else
  DEVICE_COUNT="$(adb devices | awk 'NR>1 && $2=="device" {n++} END {print n+0}')"
  [ "$DEVICE_COUNT" -eq 1 ] || fail "expected exactly one online adb target when ANDROID_SERIAL is unset; found $DEVICE_COUNT"
  ANDROID_SERIAL="$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')"
  export ANDROID_SERIAL
fi
adb get-state >/dev/null || fail "adb target is not online"
QEMU="$(adb shell getprop ro.kernel.qemu | tr -d '\r')"
[ "$QEMU" = "1" ] || fail "API36 compatibility requires an emulator"
SDK="$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
[ "$SDK" = "36" ] || fail "API36 compatibility requires Android SDK 36; found $SDK"

{
  echo "source_sha=$SOURCE_SHA"
  echo "apk_sha256=$APK_SHA"
  echo "p5_receipt_sha256=$P5_RECEIPT_SHA"
  echo "android_serial=$ANDROID_SERIAL"
  echo "ro.kernel.qemu=$QEMU"
  echo "android_sdk=$SDK"
  adb shell getprop ro.build.version.release | tr -d '\r' | sed 's/^/android_release=/'
  adb shell getprop ro.product.cpu.abi | tr -d '\r' | sed 's/^/device_abi=/'
} > "$OUT/API36_DEVICE.txt"

adb install -r "$APK" > "$OUT/install.txt"
REMOTE_APK="$(adb shell pm path "$PACKAGE" | tr -d '\r' | sed -n 's/^package://p' | head -n 1)"
[ -n "$REMOTE_APK" ] || fail "installed APK path missing"
adb pull "$REMOTE_APK" "$OUT/installed-base.apk" > "$OUT/installed-pull.txt" 2>&1 || fail "could not pull installed APK"
INSTALLED_SHA="$(sha256_file "$OUT/installed-base.apk")"
[ "$INSTALLED_SHA" = "$APK_SHA" ] || fail "installed APK bytes differ from canonical APK"
adb shell dumpsys package "$PACKAGE" > "$OUT/package.txt"
grep -Eq 'targetSdk=36([^0-9]|$)' "$OUT/package.txt" || fail "installed package targetSdk is not proven 36"

CURRENT_USER="$(adb shell am get-current-user | tr -d '\r' | tail -n 1)"
echo "$CURRENT_USER" | grep -Eq '^[0-9]+
python3 "$ROOT/tools/check_android16_ui_readiness.py" > "$OUT/API36_STATIC_UI_READINESS.txt"

set_nav_mode(){
  overlay="$1"
  mode="$2"
  adb shell cmd overlay enable-exclusive --category "$overlay" >/dev/null 2>&1 || fail "could not enable navigation overlay: $overlay"
  sleep 2
  adb shell cmd overlay list | tr -d '\r' > "$OUT/API36_OVERLAYS_$mode.txt"
  grep -E "^\[x\][[:space:]]+$overlay$" "$OUT/API36_OVERLAYS_$mode.txt" >/dev/null || fail "navigation overlay is not proven enabled after switch: $overlay"
}

launch_home(){
  adb shell am force-stop "$PACKAGE"
  adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
  sleep 2
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
}

capture_ui(){
  stem="$1"
  adb shell uiautomator dump "/sdcard/$stem.xml" >/dev/null 2>&1 || true
  adb pull "/sdcard/$stem.xml" "$OUT/$stem.xml" >/dev/null 2>&1 || true
  adb exec-out screencap -p > "$OUT/$stem.png"
  [ -s "$OUT/$stem.png" ] || fail "screenshot missing: $stem"
  [ -s "$OUT/$stem.xml" ] || fail "UI XML missing: $stem"
}

GESTURAL="com.android.internal.systemui.navbar.gestural"
THREEBUTTON="com.android.internal.systemui.navbar.threebutton"
set_nav_mode "$GESTURAL" "GESTURAL"
launch_home
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
SIZE_LINE="$(adb shell wm size | tr -d '\r' | tail -n 1)"
WIDTH="$(echo "$SIZE_LINE" | sed -n 's/.*: \([0-9][0-9]*\)x\([0-9][0-9]*\).*/\1/p')"
HEIGHT="$(echo "$SIZE_LINE" | sed -n 's/.*: \([0-9][0-9]*\)x\([0-9][0-9]*\).*/\2/p')"
echo "$WIDTH" | grep -Eq '^[0-9]+$' || fail "could not parse emulator width: $SIZE_LINE"
echo "$HEIGHT" | grep -Eq '^[0-9]+$' || fail "could not parse emulator height: $SIZE_LINE"
MIDY=$((HEIGHT/2))
ENDX=$((WIDTH/2))
adb shell rm -f /sdcard/api36-predictive-back.mp4 >/dev/null 2>&1 || true
adb shell screenrecord --time-limit 8 /sdcard/api36-predictive-back.mp4 >/dev/null 2>&1 &
REC_PID=$!
sleep 1
adb shell input swipe 2 "$MIDY" "$ENDX" "$MIDY" 350
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
wait "$REC_PID" || true
adb pull /sdcard/api36-predictive-back.mp4 "$OUT/api36-predictive-back.mp4" >/dev/null 2>&1 || fail "could not pull predictive-back recording"
[ -s "$OUT/api36-predictive-back.mp4" ] || fail "predictive-back recording missing"
capture_ui "api36-gesture-home"

set_nav_mode "$THREEBUTTON" "THREEBUTTON"
launch_home
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
adb shell input keyevent 4
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
capture_ui "api36-threebutton-home"

adb shell cmd uimode night yes >/dev/null 2>&1 || fail "could not enable dark mode"
adb shell settings put system font_scale 2.0
FONT="$(adb shell settings get system font_scale | tr -d '\r' | tail -n 1)"
echo "$FONT" | grep -Eq '^2([.]0+)?$' || fail "font_scale 2.0 not observed: $FONT"
NIGHT="$(adb shell cmd uimode night | tr -d '\r' | tail -n 1)"
echo "$NIGHT" | grep -Eiq '^Night mode:[[:space:]]*yes' || fail "dark mode not observed: $NIGHT"
launch_home
capture_ui "api36-large-dark"

{
  echo "gestural_overlay=$GESTURAL"
  echo "gestural_back_transition=PASS"
  echo "threebutton_overlay=$THREEBUTTON"
  echo "threebutton_back_transition=PASS"
  echo "font_scale=$FONT"
  echo "night_mode=$NIGHT"
  echo "send_sms=$SEND_SMS"
} > "$OUT/API36_NAV_STATE.txt"

adb logcat -b all -d > "$OUT/API36_LOGCAT.txt" || true
if grep -E 'FATAL EXCEPTION|AndroidRuntime.*app\.lomehakim' "$OUT/API36_LOGCAT.txt" >/dev/null; then fail "fatal app crash detected"; fi
if grep -Ei 'ANR in app\.lomehakim\.sos|am_anr.*app\.lomehakim\.sos|Input dispatching timed out.*app\.lomehakim\.sos' "$OUT/API36_LOGCAT.txt" >/dev/null; then fail "app ANR detected"; fi
if grep -Eq 'ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK' "$OUT/API36_LOGCAT.txt"; then fail "API36 compatibility gate must not send a real SMS"; fi
adb shell settings put system font_scale 1.0 >/dev/null 2>&1 || true
adb shell cmd uimode night no >/dev/null 2>&1 || true

python3 - "$OUT/API36_RUNTIME.json" "$P5_RECEIPT_SHA" "$INSTALLED_SHA" <<'PY'
import json,sys
out,p5sha,installed=sys.argv[1:]
data={
  "schemaVersion":1,
  "kind":"SOS_API36_AUTOMATED_RUNTIME",
  "result":"AUTOMATED_PASS",
  "sourceSha":"af6f71cc14e8721022f0e1aa442d11b9b4d52223",
  "apkSha256":"c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
  "installedApkSha256":installed,
  "p5ReceiptSha256":p5sha,
  "deviceClass":"EMULATOR",
  "roKernelQemu":"1",
  "androidSdk":36,
  "targetSdk":36,
  "checks":{
    "installLaunch":"PASS",
    "installedExactApk":"PASS",
    "launcherOnlyNavigation":"PASS",
    "gestureNavigation":"PASS",
    "threeButtonNavigation":"PASS",
    "predictiveBackRuntimeTransition":"PASS",
    "largeFont200Observed":"PASS",
    "darkModeObserved":"PASS",
    "fatalCrash":"ABSENT",
    "anr":"ABSENT",
    "realSmsSent":False
  }
}
with open(out,"w",encoding="utf-8") as f:
    json.dump(data,f,ensure_ascii=False,indent=2,sort_keys=True)
    f.write("\n")
PY
python3 "$ROOT/tools/api36_make_visual_review_template.py" "$OUT"
echo "API36_AUTOMATED_RUNTIME_PASS evidence=$OUT visual_review=$OUT/API36_VISUAL_REVIEW.json"
 || fail "could not resolve current Android user"
adb shell pm revoke --user "$CURRENT_USER" "$PACKAGE" android.permission.SEND_SMS >/dev/null 2>&1 || true
adb shell dumpsys package "$PACKAGE" > "$OUT/package-after-send-sms-revoke.txt"
SEND_SMS_LINE="$(grep -F "android.permission.SEND_SMS:" "$OUT/package-after-send-sms-revoke.txt" | tail -n 1 || true)"
case "$SEND_SMS_LINE" in
  *"granted=false"*) SEND_SMS=denied ;;
  *"granted=true"*) SEND_SMS=granted ;;
  *) SEND_SMS=unknown ;;
esac
[ "$SEND_SMS" = "denied" ] || fail "API36 gate requires SEND_SMS denied; found $SEND_SMS"
printf 'android_user=%s\npermission=android.permission.SEND_SMS\nstate=%s\npackage_line=%s\n' "$CURRENT_USER" "$SEND_SMS" "$SEND_SMS_LINE" > "$OUT/API36_SEND_SMS.txt"
python3 "$ROOT/tools/check_android16_ui_readiness.py" > "$OUT/API36_STATIC_UI_READINESS.txt"

set_nav_mode(){
  overlay="$1"
  mode="$2"
  adb shell cmd overlay enable-exclusive --category "$overlay" >/dev/null 2>&1 || fail "could not enable navigation overlay: $overlay"
  sleep 2
  adb shell cmd overlay list | tr -d '\r' > "$OUT/API36_OVERLAYS_$mode.txt"
  grep -E "^\[x\][[:space:]]+$overlay$" "$OUT/API36_OVERLAYS_$mode.txt" >/dev/null || fail "navigation overlay is not proven enabled after switch: $overlay"
}

launch_home(){
  adb shell am force-stop "$PACKAGE"
  adb shell am start -W -n "$PACKAGE/$LAUNCHER_ACTIVITY" >/dev/null
  sleep 2
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
}

capture_ui(){
  stem="$1"
  adb shell uiautomator dump "/sdcard/$stem.xml" >/dev/null 2>&1 || true
  adb pull "/sdcard/$stem.xml" "$OUT/$stem.xml" >/dev/null 2>&1 || true
  adb exec-out screencap -p > "$OUT/$stem.png"
  [ -s "$OUT/$stem.png" ] || fail "screenshot missing: $stem"
  [ -s "$OUT/$stem.xml" ] || fail "UI XML missing: $stem"
}

GESTURAL="com.android.internal.systemui.navbar.gestural"
THREEBUTTON="com.android.internal.systemui.navbar.threebutton"
set_nav_mode "$GESTURAL" "GESTURAL"
launch_home
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
SIZE_LINE="$(adb shell wm size | tr -d '\r' | tail -n 1)"
WIDTH="$(echo "$SIZE_LINE" | sed -n 's/.*: \([0-9][0-9]*\)x\([0-9][0-9]*\).*/\1/p')"
HEIGHT="$(echo "$SIZE_LINE" | sed -n 's/.*: \([0-9][0-9]*\)x\([0-9][0-9]*\).*/\2/p')"
echo "$WIDTH" | grep -Eq '^[0-9]+$' || fail "could not parse emulator width: $SIZE_LINE"
echo "$HEIGHT" | grep -Eq '^[0-9]+$' || fail "could not parse emulator height: $SIZE_LINE"
MIDY=$((HEIGHT/2))
ENDX=$((WIDTH/2))
adb shell rm -f /sdcard/api36-predictive-back.mp4 >/dev/null 2>&1 || true
adb shell screenrecord --time-limit 8 /sdcard/api36-predictive-back.mp4 >/dev/null 2>&1 &
REC_PID=$!
sleep 1
adb shell input swipe 2 "$MIDY" "$ENDX" "$MIDY" 350
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
wait "$REC_PID" || true
adb pull /sdcard/api36-predictive-back.mp4 "$OUT/api36-predictive-back.mp4" >/dev/null 2>&1 || fail "could not pull predictive-back recording"
[ -s "$OUT/api36-predictive-back.mp4" ] || fail "predictive-back recording missing"
capture_ui "api36-gesture-home"

set_nav_mode "$THREEBUTTON" "THREEBUTTON"
launch_home
python3 "$ROOT/tools/ui_smoke.py" tap-text 'עוד עזרה והגדרות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'האנשים שלי, הודעות, קווי סיוע ופרטיות'
adb shell input keyevent 4
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
capture_ui "api36-threebutton-home"

adb shell cmd uimode night yes >/dev/null 2>&1 || fail "could not enable dark mode"
adb shell settings put system font_scale 2.0
FONT="$(adb shell settings get system font_scale | tr -d '\r' | tail -n 1)"
echo "$FONT" | grep -Eq '^2([.]0+)?$' || fail "font_scale 2.0 not observed: $FONT"
NIGHT="$(adb shell cmd uimode night | tr -d '\r' | tail -n 1)"
echo "$NIGHT" | grep -Eiq '^Night mode:[[:space:]]*yes' || fail "dark mode not observed: $NIGHT"
launch_home
capture_ui "api36-large-dark"

{
  echo "gestural_overlay=$GESTURAL"
  echo "gestural_back_transition=PASS"
  echo "threebutton_overlay=$THREEBUTTON"
  echo "threebutton_back_transition=PASS"
  echo "font_scale=$FONT"
  echo "night_mode=$NIGHT"
  echo "send_sms=$SEND_SMS"
} > "$OUT/API36_NAV_STATE.txt"

adb logcat -b all -d > "$OUT/API36_LOGCAT.txt" || true
if grep -E 'FATAL EXCEPTION|AndroidRuntime.*app\.lomehakim' "$OUT/API36_LOGCAT.txt" >/dev/null; then fail "fatal app crash detected"; fi
if grep -Ei 'ANR in app\.lomehakim\.sos|am_anr.*app\.lomehakim\.sos|Input dispatching timed out.*app\.lomehakim\.sos' "$OUT/API36_LOGCAT.txt" >/dev/null; then fail "app ANR detected"; fi
if grep -Eq 'ONE_PRESS_SMS_DISPATCH_REQUESTED|ONE_PRESS_SMS_RESULT=OK' "$OUT/API36_LOGCAT.txt"; then fail "API36 compatibility gate must not send a real SMS"; fi
adb shell settings put system font_scale 1.0 >/dev/null 2>&1 || true
adb shell cmd uimode night no >/dev/null 2>&1 || true

python3 - "$OUT/API36_RUNTIME.json" "$P5_RECEIPT_SHA" "$INSTALLED_SHA" <<'PY'
import json,sys
out,p5sha,installed=sys.argv[1:]
data={
  "schemaVersion":1,
  "kind":"SOS_API36_AUTOMATED_RUNTIME",
  "result":"AUTOMATED_PASS",
  "sourceSha":"af6f71cc14e8721022f0e1aa442d11b9b4d52223",
  "apkSha256":"c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734",
  "installedApkSha256":installed,
  "p5ReceiptSha256":p5sha,
  "deviceClass":"EMULATOR",
  "roKernelQemu":"1",
  "androidSdk":36,
  "targetSdk":36,
  "checks":{
    "installLaunch":"PASS",
    "installedExactApk":"PASS",
    "launcherOnlyNavigation":"PASS",
    "gestureNavigation":"PASS",
    "threeButtonNavigation":"PASS",
    "predictiveBackRuntimeTransition":"PASS",
    "largeFont200Observed":"PASS",
    "darkModeObserved":"PASS",
    "fatalCrash":"ABSENT",
    "anr":"ABSENT",
    "realSmsSent":False
  }
}
with open(out,"w",encoding="utf-8") as f:
    json.dump(data,f,ensure_ascii=False,indent=2,sort_keys=True)
    f.write("\n")
PY
python3 "$ROOT/tools/api36_make_visual_review_template.py" "$OUT"
echo "API36_AUTOMATED_RUNTIME_PASS evidence=$OUT visual_review=$OUT/API36_VISUAL_REVIEW.json"
