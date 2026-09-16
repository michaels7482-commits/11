#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
EVIDENCE_DIR="${1:-}"
SERIAL="${2:-}"
PKG="app.lomehakim.sos"
EXPECTED_SHA="${SOS_EXPECTED_SOURCE_SHA:-}"
OUT="${EVIDENCE_DIR%/}/P5_ROUTE"
fail(){ echo "P5_ROUTE_FAIL: $*" >&2; exit 2; }

[ -d "$EVIDENCE_DIR" ] || fail "P4 evidence dir missing"
[[ "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] || fail "SOS_EXPECTED_SOURCE_SHA full 40-char lowercase SHA is required; historical defaults are forbidden"
for f in status.txt SOURCE_COMMIT.txt REPRODUCIBILITY.txt ARTIFACT_VERIFICATION.json; do [ -s "$EVIDENCE_DIR/$f" ] || fail "missing P4 evidence: $f"; done
grep -Fxq 'result=PASS' "$EVIDENCE_DIR/status.txt" || fail "P4 not PASS"
grep -Fxq 'REPRODUCIBILITY_PASS=1' "$EVIDENCE_DIR/REPRODUCIBILITY.txt" || fail "P4 reproducibility not PASS"
SOURCE_SHA="$(tr -d '\r\n' < "$EVIDENCE_DIR/SOURCE_COMMIT.txt")"
[ "$SOURCE_SHA" = "$EXPECTED_SHA" ] || fail "source SHA mismatch"
APK="$(find "$EVIDENCE_DIR" -maxdepth 1 -type f -name 'LO_MEHAKIM_SOS_TEST_*.apk' -print | head -n1)"
[ -n "$APK" ] && [ -s "$APK" ] || fail "verified APK missing"
python3 - "$EVIDENCE_DIR/ARTIFACT_VERIFICATION.json" "$APK" <<'PY'
import hashlib,json,sys
m=json.load(open(sys.argv[1],encoding='utf-8')); h=hashlib.sha256(open(sys.argv[2],'rb').read()).hexdigest()
if m.get('result')!='PASS' or m.get('schemaVersion')!=3 or h.lower()!=str(m['apk']['sha256']).lower(): raise SystemExit('P5_ROUTE_FAIL: artifact identity mismatch')
PY

[ -n "$SERIAL" ] || fail "emulator serial required"
case "$SERIAL" in emulator-*) ;; *) fail "non-emulator target forbidden" ;; esac
export ANDROID_SERIAL="$SERIAL"
[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 ] || fail "target is not emulator"
rm -rf "$OUT"; mkdir -p "$OUT"
adb install -r "$APK" > "$OUT/install.txt" 2>&1 || fail "install failed"
grep -q Success "$OUT/install.txt" || fail "install did not report Success"
adb shell pm clear "$PKG" >/dev/null

# 1) Real launcher boundary must land on HomeActivity, not the management surface.
adb shell am start -W -n "$PKG/app.lomehakim.pilot.LauncherActivity" > "$OUT/launcher.txt"
sleep 2
python3 "$ROOT/tools/ui_smoke.py" wait-text 'לא מחכים לקצה'
adb shell dumpsys activity activities > "$OUT/launcher-activity.txt"
grep -Eq 'topResumedActivity=.*app\.lomehakim\.sos/app\.lomehakim\.pilot\.HomeActivity' "$OUT/launcher-activity.txt" || fail "Launcher did not land on HomeActivity"
adb exec-out screencap -p > "$OUT/launcher-home.png" || true

# 2) Configure one private RED contact through the management surface.
adb shell am start -W -n "$PKG/app.lomehakim.pilot.MainActivity" >/dev/null
sleep 1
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

# 3) Home RED gesture must open internal QuickHelpActivity. No one-tap target exists yet,
# so this route check cannot auto-send an SMS.
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/app.lomehakim.pilot.LauncherActivity" >/dev/null
sleep 1
python3 "$ROOT/tools/ui_smoke.py" tap-text 'צריך עזרה עכשיו'
sleep 1
adb shell dumpsys activity activities > "$OUT/home-red-activity.txt"
grep -Eq 'topResumedActivity=.*app\.lomehakim\.sos/app\.lomehakim\.pilot\.QuickHelpActivity' "$OUT/home-red-activity.txt" || fail "Home RED did not open QuickHelpActivity"
adb exec-out screencap -p > "$OUT/home-red-quickhelp.png" || true

# 4) Exact-RC shortcut and widget source bindings. These are identity/routing evidence,
# not a substitute for launcher/widget-host gesture acceptance.
git show "$SOURCE_SHA:app/src/main/res/xml/shortcuts.xml" > "$OUT/shortcuts.xml"
grep -Fq 'android:targetClass="app.lomehakim.pilot.LauncherActivity"' "$OUT/shortcuts.xml" || fail "shortcut target drift"
git show "$SOURCE_SHA:app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java" > "$OUT/widget-provider.java"
grep -Fq 'new Intent(context, QuickHelpActivity.class)' "$OUT/widget-provider.java" || fail "widget target drift"
grep -Fq 'views.setOnClickPendingIntent(R.id.widget_root, pendingIntent)' "$OUT/widget-provider.java" || fail "widget root click drift"

cat > "$OUT/P5_ROUTE_RECEIPT.txt" <<EOF
result=PASS
kind=P5_ROUTE_RUNTIME
p5_pass_claimed=0
source_sha=$SOURCE_SHA
launcher_to_home=PASS
home_red_to_quickhelp=PASS
static_shortcut_exact_rc_contract=PASS
static_shortcut_target_runtime=PASS
static_shortcut_launcher_gesture=PENDING_LAUNCHER_GESTURE
widget_exact_rc_static_contract=PASS
widget_runtime_tap=PENDING_HOST_GESTURE
sms_sent_by_test=0
physical_authority=0
EOF

echo "P5_ROUTE_PASS source_sha=$SOURCE_SHA p5_pass_claimed=0 output=$OUT"
