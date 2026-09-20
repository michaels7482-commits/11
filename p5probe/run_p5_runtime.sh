#!/usr/bin/env bash
set -u

ROOT=/workspace
INPUT="$ROOT/p5-input"
RESULT="$ROOT/p5-result"
RUNTIME="$ROOT/p5-runtime"
PUBLIC="$ROOT/p5-public"
APK_SHA="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
SOURCE_SHA="af6f71cc14e8721022f0e1aa442d11b9b4d52223"

rm -rf "$INPUT" "$RESULT" "$RUNTIME" "$PUBLIC"
mkdir -p "$INPUT" "$RESULT" "$RUNTIME" "$PUBLIC"
cp "$ROOT/SOS_CURRENT_TEST.apk" "$INPUT/SOS_CURRENT_TEST.apk"
cp "$ROOT/P4_INDEPENDENT_RECEIPT.json" "$INPUT/P4_INDEPENDENT_RECEIPT.json"

actual="$(sha256sum "$INPUT/SOS_CURRENT_TEST.apk" | awk '{print $1}')"
if [ "$actual" != "$APK_SHA" ]; then
  printf 'result=FAIL\nreason=APK_HASH_MISMATCH\nactual=%s\nexpected=%s\n' "$actual" "$APK_SHA" > "$PUBLIC/RUNTIME_STATUS.txt"
  exec python3 -m http.server "${PORT:-8080}" --bind 0.0.0.0 --directory "$PUBLIC"
fi

export PATH="${ANDROID_SDK_ROOT:-/opt/android-sdk-linux}/platform-tools:${ANDROID_SDK_ROOT:-/opt/android-sdk-linux}/emulator:${ANDROID_SDK_ROOT:-/opt/android-sdk-linux}/cmdline-tools/latest/bin:$PATH"
export ANDROID_AVD_HOME="/home/nonroot/.android/avd"

{
  echo "result=STARTING"
  echo "source_sha=$SOURCE_SHA"
  echo "apk_sha256=$APK_SHA"
  echo "avd=sos_p5_api35"
  echo "started_at=$(date -u +%FT%TZ)"
} > "$RUNTIME/RUNTIME_STATUS.txt"

adb kill-server >/dev/null 2>&1 || true
adb start-server >/dev/null 2>&1 || true

emulator -avd sos_p5_api35 \
  -no-window -no-audio -no-boot-anim -no-snapshot \
  -accel off -gpu swiftshader_indirect -memory 1024 -cores 1 \
  > "$RUNTIME/emulator.log" 2>&1 &
EMU_PID=$!

ready=0
for i in $(seq 1 450); do
  if ! kill -0 "$EMU_PID" 2>/dev/null; then
    echo "emulator_process_died=1" >> "$RUNTIME/RUNTIME_STATUS.txt"
    break
  fi
  state="$(adb get-state 2>/dev/null || true)"
  sdk="$(adb shell getprop ro.build.version.sdk 2>/dev/null | tr -d '\r' || true)"
  pm="$(adb shell pm path android 2>/dev/null | tr -d '\r' || true)"
  if [ "$state" = "device" ] && [ "$sdk" = "35" ] && printf '%s' "$pm" | grep -q '^package:'; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  {
    echo "result=FAIL"
    echo "reason=EMULATOR_NOT_READY"
    echo "finished_at=$(date -u +%FT%TZ)"
  } > "$RUNTIME/RUNTIME_STATUS.txt"
  cp -a "$RUNTIME/." "$PUBLIC/"
  exec python3 -m http.server "${PORT:-8080}" --bind 0.0.0.0 --directory "$PUBLIC"
fi

adb install -r "$INPUT/SOS_CURRENT_TEST.apk" > "$RUNTIME/preinstall-target.txt" 2>&1 || true
adb install -r "$ROOT/SOS_P5_PROBE.apk" > "$RUNTIME/install-probe.txt" 2>&1 || true

for pkg in com.android.messaging com.google.android.apps.messaging com.android.mms; do
  adb shell pm disable-user --user 0 "$pkg" >/dev/null 2>&1 || true
done

handler="$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d smsto:0501234567 2>/dev/null | tr -d '\r' | tail -n 1 || true)"
{
  echo "android_sdk=$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
  echo "android_release=$(adb shell getprop ro.build.version.release | tr -d '\r')"
  echo "device_state=$(adb get-state 2>/dev/null || true)"
  echo "sms_handler=$handler"
} > "$RUNTIME/EMULATOR_READY.txt"

case "$handler" in
  app.lomehakim.p5probe/*) ;;
  *)
    {
      echo "result=FAIL"
      echo "reason=TEST_SMS_HANDLER_NOT_SELECTED"
      echo "sms_handler=$handler"
    } > "$RUNTIME/RUNTIME_STATUS.txt"
    cp -a "$RUNTIME/." "$PUBLIC/"
    exec python3 -m http.server "${PORT:-8080}" --bind 0.0.0.0 --directory "$PUBLIC"
    ;;
esac

cd "$ROOT"
set +e
SOS_UI_SMOKE_TIMEOUT=35 bash "$ROOT/ci/p5_emulator_from_p4.sh" "$INPUT" "$RESULT" > >(tee "$RUNTIME/P5_RUN.log") 2>&1
P5_RC=${PIPESTATUS[0]}
set -e

rm -rf "$PUBLIC"
mkdir -p "$PUBLIC"
cp -a "$RESULT/." "$PUBLIC/" 2>/dev/null || true
cp -a "$RUNTIME/." "$PUBLIC/" 2>/dev/null || true

if [ "$P5_RC" -eq 0 ] && [ -s "$PUBLIC/P5_RECEIPT.json" ]; then
  {
    echo "result=PASS"
    echo "p5_rc=0"
    echo "source_sha=$SOURCE_SHA"
    echo "apk_sha256=$APK_SHA"
    echo "finished_at=$(date -u +%FT%TZ)"
  } > "$PUBLIC/RUNTIME_STATUS.txt"
else
  {
    echo "result=FAIL"
    echo "p5_rc=$P5_RC"
    echo "source_sha=$SOURCE_SHA"
    echo "apk_sha256=$APK_SHA"
    echo "finished_at=$(date -u +%FT%TZ)"
  } > "$PUBLIC/RUNTIME_STATUS.txt"
fi

exec python3 -m http.server "${PORT:-8080}" --bind 0.0.0.0 --directory "$PUBLIC"
