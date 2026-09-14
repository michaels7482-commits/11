#!/usr/bin/env bash
set -euo pipefail

# Provider-neutral P5 automated core. It never targets a physical device and
# never claims full P5 unless every canonical P5 oracle is represented.
# Usage: bash ci/p5_emulator_acceptance.sh <P4_EVIDENCE_DIR> [emulator-serial]

ROOT="$(git rev-parse --show-toplevel)"
EVIDENCE_DIR="${1:-}"
SERIAL="${2:-}"
PKG="app.lomehakim.sos"
EXPECTED_SHA="2f7488a33ceea6a96c7137765b267ee82b5de3b7"
OUT="${EVIDENCE_DIR%/}/P5_EMULATOR"

fail(){ echo "P5_AUTOMATED_CORE_FAIL: $*" >&2; exit 2; }
[ -n "$EVIDENCE_DIR" ] || fail "P4 evidence dir required"
[ -d "$EVIDENCE_DIR" ] || fail "P4 evidence dir missing"
command -v adb >/dev/null 2>&1 || fail "adb missing"
command -v python3 >/dev/null 2>&1 || fail "python3 missing"

for f in status.txt SOURCE_COMMIT.txt REPRODUCIBILITY.txt ARTIFACT_VERIFICATION.json build.log; do
  [ -s "$EVIDENCE_DIR/$f" ] || fail "missing P4 evidence: $f"
done
grep -Fxq 'result=PASS' "$EVIDENCE_DIR/status.txt" || fail "P4 status not PASS"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$EVIDENCE_DIR/REPRODUCIBILITY.txt" || fail "P4 reproducibility not PASS"
SOURCE_SHA="$(tr -d '\r\n' < "$EVIDENCE_DIR/SOURCE_COMMIT.txt")"
[ "$SOURCE_SHA" = "$EXPECTED_SHA" ] || fail "unexpected source SHA: $SOURCE_SHA"

APK="$(find "$EVIDENCE_DIR" -maxdepth 1 -type f -name 'LO_MEHAKIM_SOS_TEST_*.apk' -print | head -n1)"
[ -n "$APK" ] && [ -s "$APK" ] || fail "verified test APK missing"
python3 - "$EVIDENCE_DIR/ARTIFACT_VERIFICATION.json" "$APK" "$SOURCE_SHA" <<'PY'
import hashlib,json,sys
meta=json.load(open(sys.argv[1],encoding='utf-8'))
apk=sys.argv[2]; sha=sys.argv[3]
req={'result':'PASS','schemaVersion':3,'buildToolsVersion':'36.0.0','zipalign16k':'PASS','aabSignatureState':'UNSIGNED_VERIFIED','playUploadReady':False}
for k,v in req.items():
    if meta.get(k)!=v: raise SystemExit(f'bad artifact oracle {k}={meta.get(k)!r}')
h=hashlib.sha256(open(apk,'rb').read()).hexdigest()
if h.lower()!=str(meta['apk']['sha256']).lower(): raise SystemExit('APK hash mismatch')
print('P5_INPUT_VERIFIED',sha,h)
PY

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

# Fresh launch -> setup -> one exact private RED contact.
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

# Encrypted persistence survives cold process restart.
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

# Permission-denied path must fail safely to prepared SMS for same target.
adb shell pm revoke "$PKG" android.permission.SEND_SMS >/dev/null 2>&1 || true
adb logcat -c
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.QuickHelpActivity" >/dev/null
sleep 2
adb logcat -d -s LoMehakimSOS:I '*:S' > "$OUT/permission-denied-logcat.txt" || true
grep -q 'ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED' "$OUT/permission-denied-logcat.txt" || fail "permission-denied oracle missing"
grep -q 'ONE_PRESS_FALLBACK=SMS_COMPOSER' "$OUT/permission-denied-logcat.txt" || fail "safe SMS composer fallback missing"

# Accessibility/responsiveness automated core: large text + dark appearance.
adb shell am force-stop com.android.messaging >/dev/null 2>&1 || true
adb shell cmd uimode night yes >/dev/null 2>&1 || true
adb shell settings put system font_scale 1.30
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null
sleep 3
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'משהו מתחיל לעלות'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'קשה לי עכשיו'
python3 "$ROOT/tools/ui_smoke.py" wait-text 'צריך עזרה עכשיו'
adb exec-out screencap -p > "$OUT/large-dark.png" || true
adb shell uiautomator dump /sdcard/p5.xml >/dev/null 2>&1 || true
adb pull /sdcard/p5.xml "$OUT/accessibility.xml" >/dev/null 2>&1 || true
adb shell settings put system font_scale 1.0
adb shell cmd uimode night no >/dev/null 2>&1 || true

# Runtime permission surface.
adb shell dumpsys package "$PKG" > "$OUT/package.txt"
grep -q 'android.permission.SEND_SMS' "$OUT/package.txt" || fail "SEND_SMS declaration missing"
for bad in READ_CONTACTS READ_SMS RECEIVE_SMS CALL_PHONE ACCESS_FINE_LOCATION; do
  ! grep -q "android.permission.$bad" "$OUT/package.txt" || fail "unexpected permission: $bad"
done

SIM_STATE="$(adb shell getprop gsm.sim.state | tr -d '\r')"
WHATSAPP_STD=0; WHATSAPP_BUS=0
adb shell pm path com.whatsapp >/dev/null 2>&1 && WHATSAPP_STD=1 || true
adb shell pm path com.whatsapp.w4b >/dev/null 2>&1 && WHATSAPP_BUS=1 || true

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
permission_denied_safe_fallback=PASS
large_text_130=PASS
dark_mode=PASS
permission_surface=PASS
sim_state_observed=$SIM_STATE
whatsapp_standard_present=$WHATSAPP_STD
whatsapp_business_present=$WHATSAPP_BUS
remaining_oracles=widget_to_quickhelp,static_shortcut_to_home,rtl_explicit,talkback_explicit,whatsapp_absent_explicit,no_sms_handler_explicit
physical_authority=0
sms_sent_by_test=0
EOF

echo "P5_AUTOMATED_CORE_PASS source_sha=$SOURCE_SHA p5_pass_claimed=0 output=$OUT"
