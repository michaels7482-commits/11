#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

APK="${1:?usage: ci/gates/permission_surface_lock.sh <path-to-apk>}"
[ -s "$APK" ] || { echo "PERMISSION_SURFACE_FAIL: APK missing or empty: $APK" >&2; exit 2; }
OUT_DIR="${SOS_PERMISSION_EVIDENCE_DIR:-$ROOT/dist/ci/gates}"
mkdir -p "$OUT_DIR"

AAPT2=""
if [ -n "${ANDROID_HOME:-}" ] && [ -x "$ANDROID_HOME/build-tools/36.0.0/aapt2" ]; then
  AAPT2="$ANDROID_HOME/build-tools/36.0.0/aapt2"
elif [ -n "${ANDROID_SDK_ROOT:-}" ] && [ -x "$ANDROID_SDK_ROOT/build-tools/36.0.0/aapt2" ]; then
  AAPT2="$ANDROID_SDK_ROOT/build-tools/36.0.0/aapt2"
elif command -v aapt2 >/dev/null 2>&1; then
  AAPT2="$(command -v aapt2)"
fi
[ -n "$AAPT2" ] || { echo "PERMISSION_SURFACE_FAIL: aapt2 Build Tools 36.0.0 not found" >&2; exit 3; }

BADGING="$OUT_DIR/permission_badging.txt"
"$AAPT2" dump badging "$APK" | tee "$BADGING" >/dev/null
PERMS_FILE="$OUT_DIR/declared_permissions.txt"
sed -n "s/^uses-permission: name='\([^']*\)'.*/\1/p" "$BADGING" | sort -u > "$PERMS_FILE"

REQUIRED="android.permission.SEND_SMS"
# Under the current approved Play exception, SEND_SMS is the only SMS/CallLog-group
# permission this product is allowed to rely on. Any sibling permission is a hard failure.
SMS_CALLLOG_FORBIDDEN=(
  android.permission.READ_SMS
  android.permission.RECEIVE_SMS
  android.permission.RECEIVE_MMS
  android.permission.RECEIVE_WAP_PUSH
  android.permission.WRITE_SMS
  android.permission.READ_CALL_LOG
  android.permission.WRITE_CALL_LOG
  android.permission.PROCESS_OUTGOING_CALLS
)

# These are not all equivalent Play-policy violations. They are deliberately locked out
# by the product's current privacy/release design because each expands policy, review,
# background, or data-access surface. Adding one later requires an explicit design change.
PRODUCT_SURFACE_FORBIDDEN=(
  android.permission.READ_CONTACTS
  android.permission.ACCESS_FINE_LOCATION
  android.permission.ACCESS_COARSE_LOCATION
  android.permission.ACCESS_BACKGROUND_LOCATION
  android.permission.RECORD_AUDIO
  android.permission.CALL_PHONE
  android.permission.INTERNET
  android.permission.SYSTEM_ALERT_WINDOW
  android.permission.SCHEDULE_EXACT_ALARM
  android.permission.USE_FULL_SCREEN_INTENT
  android.permission.QUERY_ALL_PACKAGES
  android.permission.MANAGE_EXTERNAL_STORAGE
  android.permission.REQUEST_INSTALL_PACKAGES
)

FAILS=0
VIOLATIONS_FILE="$OUT_DIR/permission_violations.txt"
: > "$VIOLATIONS_FILE"

if grep -Fxq "$REQUIRED" "$PERMS_FILE"; then
  echo "PASS required permission: $REQUIRED"
else
  echo "FAIL required permission missing: $REQUIRED" >&2
  printf 'missing:%s\n' "$REQUIRED" >> "$VIOLATIONS_FILE"
  FAILS=$((FAILS + 1))
fi

for permission in "${SMS_CALLLOG_FORBIDDEN[@]}"; do
  if grep -Fxq "$permission" "$PERMS_FILE"; then
    echo "FAIL forbidden SMS/CallLog permission: $permission" >&2
    printf 'sms_calllog:%s\n' "$permission" >> "$VIOLATIONS_FILE"
    FAILS=$((FAILS + 1))
  fi
done

for permission in "${PRODUCT_SURFACE_FORBIDDEN[@]}"; do
  if grep -Fxq "$permission" "$PERMS_FILE"; then
    echo "FAIL locked product permission surface: $permission" >&2
    printf 'product_surface:%s\n' "$permission" >> "$VIOLATIONS_FILE"
    FAILS=$((FAILS + 1))
  fi
done

APK_SHA="$(python3 - "$APK" <<'PY'
import hashlib, sys
h = hashlib.sha256()
with open(sys.argv[1], 'rb') as f:
    for chunk in iter(lambda: f.read(1024 * 1024), b''):
        h.update(chunk)
print(h.hexdigest())
PY
)"

python3 - "$OUT_DIR/permission_surface_lock.json" "$APK" "$APK_SHA" "$PERMS_FILE" "$VIOLATIONS_FILE" "$FAILS" <<'PY'
import datetime
import json
import pathlib
import sys

out, apk, digest, perms_path, violations_path, failures = sys.argv[1:]
perms = [x for x in pathlib.Path(perms_path).read_text(encoding="utf-8").splitlines() if x]
violations = [x for x in pathlib.Path(violations_path).read_text(encoding="utf-8").splitlines() if x]
payload = {
    "gate": "G-P4-PERMISSION-SURFACE",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    "artifact": apk,
    "artifact_sha256": digest,
    "required_permission": "android.permission.SEND_SMS",
    "declared_permissions": perms,
    "violations": violations,
    "failure_count": int(failures),
    "result": "PASS" if int(failures) == 0 else "FAIL",
}
pathlib.Path(out).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY

if [ "$FAILS" -ne 0 ]; then
  echo "PERMISSION_SURFACE_FAIL failures=$FAILS receipt=$OUT_DIR/permission_surface_lock.json" >&2
  exit 1
fi

echo "PERMISSION_SURFACE_PASS apk_sha256=$APK_SHA receipt=$OUT_DIR/permission_surface_lock.json"
