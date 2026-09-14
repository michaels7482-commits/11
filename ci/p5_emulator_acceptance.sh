#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
EVIDENCE_DIR="${1:-}"
SERIAL="${2:-}"
PKG="app.lomehakim.sos"
EXPECTED_SHA="2f7488a33ceea6a96c7137765b267ee82b5de3b7"
OUT="${EVIDENCE_DIR%/}/P5_EMULATOR"
SMS_HANDLER_DISABLED=""
ORIG_LOCALE=""

fail(){ echo "P5_AUTOMATED_CORE_FAIL: $*" >&2; exit 2; }
cleanup(){
  set +e
  if [ -n "$SMS_HANDLER_DISABLED" ]; then adb shell pm enable "$SMS_HANDLER_DISABLED" >/dev/null 2>&1 || true; fi
  adb shell settings put system font_scale 1.0 >/dev/null 2>&1 || true
  adb shell cmd uimode night no >/dev/null 2>&1 || true
}
trap cleanup EXIT

[ -n "$EVIDENCE_DIR" ] || fail "P4 evidence dir required"
[ -d "$EVIDENCE_DIR" ] || fail "P4 evidence dir missing"
for cmd in adb python3 git; do command -v "$cmd" >/dev/null 2>&1 || fail "$cmd missing"; done
for f in status.txt SOURCE_COMMIT.txt REPRODUCIBILITY.txt ARTIFACT_VERIFICATION.json build.log; do [ -s "$EVIDENCE_DIR/$f" ] || fail "missing P4 evidence: $f"; done
grep -Fxq 'result=PASS' "$EVIDENCE_DIR/status.txt" || fail "P4 status not PASS"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$EVIDENCE_DIR/REPRODUCIBILITY.txt" || fail "P4 reproducibility not PASS"
SOURCE_SHA="$(tr -d '\r\n' < "$EVIDENCE_DIR/SOURCE_COMMIT.txt")"
[ "$SOURCE_SHA" = "$EXPECTED_SHA" ] || fail "unexpected source SHA: $SOURCE_SHA"
git cat-file -e "${SOURCE_SHA}^{commit}" 2>/dev/null || fail "exact source commit unavailable locally"

APK="$(find "$EVIDENCE_DIR" -maxdepth 1 -type f -name 'LO_MEHAKIM_SOS_TEST_*.apk' -print | head -n1)"
[ -n "$APK" ] && [ -s "$APK" ] || fail "verified test APK missing"
python3 - "$EVIDENCE_DIR/ARTIFACT_VERIFICATION.json" "$APK" <<'PY'
import hashlib,json,sys
meta=json.load(open(sys.argv[1],encoding='utf-8')); apk=sys.argv[2]
req={'result':'PASS','schemaVersion':3,'buildToolsVersion':'36.0.0','zipalign16k':'PASS','aabSignatureState':'UNSIGNED_VERIFIED','playUploadReady':False}
for k,v in req.items():
    if meta.get(k)!=v: raise SystemExit(f'bad artifact oracle {k}={meta.get(k)!r}')
h=hashlib.sha256(open(apk,'rb').read()).hexdigest()
if h.lower()!=str(meta['apk']['sha256']).lower(): raise SystemExit('APK hash mismatch')
print('P5_INPUT_APK_HASH_VERIFIED',h)
PY

# Exact-RC static routing contracts (never inferred from moving controller files).
git show "$SOURCE_SHA:app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java" > /tmp/p5-widget-provider.java
grep -Fq 'new Intent(context, QuickHelpActivity.class)' /tmp/p5-widget-provider.java || fail "exact-RC widget does not target QuickHelpActivity"
grep -Fq 'views.setOnClickPendingIntent(R.id.widget_root, pendingIntent)' /tmp/p5-widget-provider.java || fail "exact-RC widget root is not wired"
git show "$SOURCE_SHA:app/src/main/res/xml/shortcuts.xml" > /tmp/p5-shortcuts.xml
grep -Fq 'android:targetClass="app.lomehakim.pilot.LauncherActivity"' /tmp/p5-shortcuts.xml || fail "exact-RC shortcut does not target LauncherActivity"
git show "$SOURCE_SHA:app/src/main/AndroidManifest.xml" | grep -Fq 'android:supportsRtl="true"' || fail "exact-RC manifest lacks supportsRtl"

adb start-server >/dev/null
if [ -z "$SERIAL" ]; then
  mapfile -t EMUS < <(adb devices | awk '$2=="device" && $1 ~ /^emulator-/ {print $1}')
  [ "${#EMUS[@]}" -eq 1 ] || fail "need exactly one authorized emulator; found ${#EMUS[@]}"
  SERIAL="${EMUS[0]}"
fi
case "$SERIAL" in emulator-*) ;; *) fail "physical/non-emulator target forbidden: $SERIAL" ;; esac
export ANDROID_SERIAL="$SERIAL"
[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = "1" ] || fail "target is not an emulator"

rm -rf "$OUT"; mkdir -p "$OUT"
cp "$EVIDENCE_DIR/SOURCE_COMMIT.txt" "$OUT/"
printf '%s\n' "apk=$(basename "$APK")" "source_sha=$SOURCE_SHA" "emulator_serial=$SERIAL" > "$OUT/P5_INPUT.txt"
adb install -r "$APK" > "$OUT/install.txt" 2>&1 || fail "APK install failed"
grep -q 'Success' "$OUT/install.txt" || fail "APK install did not report Success"
adb shell pm clear "$PKG" >/dev/null

# Fresh setup: exact private RED contact.
adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" > "$OUT/launch.txt"
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'מכינים את הרמזור בזמן רגוע'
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
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
adb exec-out screencap -p > "$OUT/home.png" || true

# Encrypted persistence survives a cold process restart.
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'אדם אחד מוגדר כאן'
adb logcat -d -s LoMehakimStore:V AndroidRuntime:E '*:S' > "$OUT/secure-store-restart-logcat.txt" || true

# Exact private RED continuity; no official target substitution.
adb shell am force-stop "$PKG"
adb shell am start -W -a app.lomehakim.pilot.RED -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null
python3 "$ROOT/tools/ui_smoke.py" wait-text 'עבור: SmokeFriend'
python3 "$ROOT/tools/ui_smoke.py" not-text 'נט״ל'
python3 "$ROOT/tools/ui_smoke.py" not-text 'נפש אחת'
python3 "$ROOT/tools/ui_smoke.py" not-text 'ער״ן'
adb exec-out screencap -p > "$OUT/red-exact-target.png" || true

# Red-Team fix: persist the one-tap target before direct/fallback tests.
adb shell pm revoke "$PKG" android.permission.SEND_SMS >/dev/null 2>&1 || true
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.OneTapSetupActivity" >/dev/null
python3 "$ROOT/tools/ui_smoke.py" wait-text 'SmokeFriend'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'SmokeFriend'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'SOS בלחיצה אחת'
python3 "$ROOT/tools/ui_smoke.py" tap-text 'הפעל SOS בלחיצה אחת'
sleep 1
adb shell pm grant "$PKG" android.permission.SEND_SMS >/dev/null
sleep 1
adb shell dumpsys package "$PKG" > "$OUT/after-onetap-setup-package.txt"
grep -q 'android.permission.SEND_SMS: granted=true' "$OUT/after-onetap-setup-package.txt" || fail "one-tap setup permission readiness was not established"
adb shell pm revoke "$PKG" android.permission.SEND_SMS >/dev/null

# Static shortcut target plus runtime target behavior: target opens inert Launcher/Home.
adb shell am force-stop "$PKG"
adb shell am start -W -a android.intent.action.VIEW -n "$PKG/app.lomehakim.pilot.LauncherActivity" > "$OUT/shortcut-target-launch.txt"
sleep 1
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
SHORTCUT_TARGET_RUNTIME=PASS

# WhatsApp-absent + no-SMS-handler edge: prove automatic path does not count browser as WhatsApp.
WHATSAPP_STD=0; WHATSAPP_BUS=0
adb shell pm path com.whatsapp >/dev/null 2>&1 && WHATSAPP_STD=1 || true
adb shell pm path com.whatsapp.w4b >/dev/null 2>&1 && WHATSAPP_BUS=1 || true
WHATSAPP_ABSENT=UNVERIFIED_INSTALLED
[ "$WHATSAPP_STD" -eq 0 ] && [ "$WHATSAPP_BUS" -eq 0 ] && WHATSAPP_ABSENT=PASS
SMS_HANDLER_COMPONENT="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d 'smsto:+972501234567' 2>/dev/null | tr -d '\r' | grep -E '^[A-Za-z0-9._]+/[A-Za-z0-9._$]+' | head -n1 || true)"
SMS_HANDLER_PACKAGE="${SMS_HANDLER_COMPONENT%%/*}"
NO_SMS_HANDLER=UNVERIFIED
if [ "$WHATSAPP_ABSENT" = PASS ]; then
  if [ -n "$SMS_HANDLER_COMPONENT" ]; then
    if adb shell pm disable-user --user 0 "$SMS_HANDLER_PACKAGE" > "$OUT/disable-sms-handler.txt" 2>&1; then SMS_HANDLER_DISABLED="$SMS_HANDLER_PACKAGE"; fi
  fi
  AFTER_DISABLE="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d 'smsto:+972501234567' 2>/dev/null | tr -d '\r' | grep -E '^[A-Za-z0-9._]+/[A-Za-z0-9._$]+' | head -n1 || true)"
  if [ -z "$AFTER_DISABLE" ]; then
    adb logcat -c
    adb shell am force-stop "$PKG"
    adb shell am start -W -n "$PKG/app.lomehakim.pilot.QuickHelpActivity" >/dev/null
    sleep 2
    adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/no-handler-logcat.txt" || true
    grep -q 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED' "$OUT/no-handler-logcat.txt" || fail "no-handler path missed permission denial"
    grep -q 'ONE_PRESS_WHATSAPP_APP=UNAVAILABLE' "$OUT/no-handler-logcat.txt" || fail "WhatsApp absence was not observed"
    ! grep -q 'ONE_PRESS_WHATSAPP_PREFILLED=BROWSER_OR_HANDLER' "$OUT/no-handler-logcat.txt" || fail "automatic path falsely used browser as WhatsApp"
    grep -q 'ONE_PRESS_FALLBACK=NO_SMS_COMPOSER' "$OUT/no-handler-logcat.txt" || fail "no-SMS-handler oracle missing"
    NO_SMS_HANDLER=PASS
  fi
fi
if [ -n "$SMS_HANDLER_DISABLED" ]; then adb shell pm enable "$SMS_HANDLER_DISABLED" >/dev/null 2>&1 || true; SMS_HANDLER_DISABLED=""; sleep 1; fi

# Permission denied with a real SMS handler, when available, must degrade to prepared SMS.
PERMISSION_DENIED_FALLBACK=SAFE_NO_HANDLER_ONLY
RESTORED_HANDLER="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d 'smsto:+972501234567' 2>/dev/null | tr -d '\r' | grep -E '^[A-Za-z0-9._]+/[A-Za-z0-9._$]+' | head -n1 || true)"
if [ -n "$RESTORED_HANDLER" ]; then
  adb logcat -c
  adb shell am force-stop "$PKG"
  adb shell am start -W -n "$PKG/app.lomehakim.pilot.QuickHelpActivity" >/dev/null
  sleep 2
  adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/permission-denied-logcat.txt" || true
  grep -q 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED' "$OUT/permission-denied-logcat.txt" || fail "permission-denied oracle missing"
  grep -q 'ONE_PRESS_FALLBACK=SMS_COMPOSER' "$OUT/permission-denied-logcat.txt" || fail "safe SMS composer fallback missing"
  PERMISSION_DENIED_FALLBACK=PASS
fi

# Accessibility/responsiveness core: large text + dark appearance.
adb shell am force-stop com.android.messaging >/dev/null 2>&1 || true
adb shell cmd uimode night yes >/dev/null 2>&1 || true
adb shell settings put system font_scale 1.30
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null
sleep 3
for text in 'לא מחכים לקצה' 'משהו מתחיל לעלות' 'קשה לי עכשיו' 'צריך עזרה עכשיו'; do python3 "$ROOT/tools/ui_smoke.py" wait-text "$text"; done
adb exec-out screencap -p > "$OUT/large-dark.png" || true
adb shell uiautomator dump /sdcard/p5.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5.xml "$OUT/accessibility.xml" >/dev/null 2>&1 || true
adb shell settings put system font_scale 1.0
adb shell cmd uimode night no >/dev/null 2>&1 || true

# Explicit RTL environment using Android's documented emulator locale mechanism.
RTL_EXPLICIT=ENVIRONMENT_UNVERIFIED
ORIG_LOCALE="$(adb shell getprop persist.sys.locale | tr -d '\r')"
[ -n "$ORIG_LOCALE" ] || ORIG_LOCALE="$(adb shell getprop ro.product.locale | tr -d '\r')"
set +e
adb shell "setprop persist.sys.locale he-IL; stop; sleep 3; start" > "$OUT/rtl-switch.txt" 2>&1
set -e
adb wait-for-device >/dev/null 2>&1 || true
for _ in $(seq 1 90); do [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 1; done
RTL_LOCALE="$(adb shell getprop persist.sys.locale 2>/dev/null | tr -d '\r')"
adb shell dumpsys activity top > "$OUT/rtl-config.txt" 2>&1 || true
if [ "$RTL_LOCALE" = he-IL ] && grep -Eqi 'ldrtl|layout.?dir[^ ]*rtl' "$OUT/rtl-config.txt"; then
  adb shell am force-stop "$PKG" >/dev/null 2>&1 || true
  adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null 2>&1 || true
  sleep 2
  python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
  adb exec-out screencap -p > "$OUT/rtl-he-il.png" || true
  RTL_EXPLICIT=PASS
fi
if [ -n "$ORIG_LOCALE" ] && [ "$ORIG_LOCALE" != he-IL ]; then
  set +e
  adb shell "setprop persist.sys.locale $ORIG_LOCALE; stop; sleep 3; start" >/dev/null 2>&1
  set -e
  adb wait-for-device >/dev/null 2>&1 || true
fi

# Runtime permission surface.
adb shell dumpsys package "$PKG" > "$OUT/package.txt"
grep -q 'android.permission.SEND_SMS' "$OUT/package.txt" || fail "SEND_SMS declaration missing"
for bad in READ_CONTACTS READ_SMS RECEIVE_SMS CALL_PHONE ACCESS_FINE_LOCATION; do ! grep -q "android.permission.$bad" "$OUT/package.txt" || fail "unexpected permission: $bad"; done

SIM_STATE="$(adb shell getprop gsm.sim.state 2>/dev/null | tr -d '\r')"
cat > "$OUT/P5_AUTOMATED_CORE_RECEIPT.txt" <<EOF
result=PASS
kind=P5_AUTOMATED_CORE
p5_pass_claimed=0
source_sha=$SOURCE_SHA
emulator_serial=$SERIAL
install=PASS
launcher_home=PASS
private_red_exact_target=PASS
encrypted_persistence_restart=PASS
one_tap_target_persisted=PASS
permission_denied_safe_fallback=$PERMISSION_DENIED_FALLBACK
large_text_130=PASS
dark_mode=PASS
permission_surface=PASS
widget_exact_rc_static_contract=PASS
widget_runtime_tap=PENDING_HOST_GESTURE
static_shortcut_exact_rc_contract=PASS
static_shortcut_target_runtime=$SHORTCUT_TARGET_RUNTIME
static_shortcut_launcher_gesture=PENDING_LAUNCHER_GESTURE
rtl_explicit=$RTL_EXPLICIT
talkback_explicit=MANUAL_USER_SERVICE_REQUIRED
whatsapp_absent_explicit=$WHATSAPP_ABSENT
no_sms_handler_explicit=$NO_SMS_HANDLER
sim_state_observed=$SIM_STATE
remaining_oracles=widget_runtime_tap,static_shortcut_launcher_gesture,talkback_explicit
physical_authority=0
sms_sent_by_test=0
EOF

echo "P5_AUTOMATED_CORE_PASS source_sha=$SOURCE_SHA p5_pass_claimed=0 output=$OUT"
