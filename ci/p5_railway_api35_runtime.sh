#!/usr/bin/env bash
set -uo pipefail

ROOT=/work
INPUT="$ROOT/p5-runtime-input"
OUT="$ROOT/p5-output"
PORT="${PORT:-8080}"
APK_SHA="c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734"
RC_SHA="af6f71cc14e8721022f0e1aa442d11b9b4d52223"

mkdir -p "$OUT"
exec > >(tee -a "$OUT/RUNTIME_LOG.txt") 2>&1

echo "P5_RAILWAY_RUNTIME_BEGIN"
echo "utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "arch=$(uname -m)"
echo "kvm=$(test -e /dev/kvm && echo yes || echo no)"
echo "input_apk_sha=$(sha256sum "$INPUT/SOS_CURRENT_TEST.apk" | awk '{print $1}')"

run_p5() {
  set -euo pipefail

  test -s "$INPUT/SOS_CURRENT_TEST.apk"
  test -s "$INPUT/P4_INDEPENDENT_RECEIPT.json"
  test "$(sha256sum "$INPUT/SOS_CURRENT_TEST.apk" | awk '{print $1}')" = "$APK_SHA"

  export ANDROID_HOME="${ANDROID_HOME:-/root/android-sdk}"
  export ANDROID_SDK_ROOT="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
  export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"

  command -v emulator
  command -v adb
  command -v avdmanager
  test -d "$ANDROID_HOME/system-images/android-35/google_apis_playstore/x86_64"

  rm -rf /root/.android/avd/sos35.avd /root/.android/avd/sos35.ini
  mkdir -p /root/.android/avd
  echo no | avdmanager create avd --force -n sos35 -k "system-images;android-35;google_apis_playstore;x86_64"

  {
    echo "hw.ramSize=1536"
    echo "hw.cpu.ncore=2"
    echo "hw.gpu.enabled=yes"
    echo "hw.gpu.mode=swiftshader_indirect"
    echo "hw.lcd.width=480"
    echo "hw.lcd.height=800"
    echo "hw.lcd.density=240"
    echo "disk.dataPartition.size=1536M"
  } >> /root/.android/avd/sos35.avd/config.ini

  adb kill-server >/dev/null 2>&1 || true
  adb start-server >/dev/null

  emulator -avd sos35     -no-window -no-audio -no-boot-anim -no-snapshot     -accel off -gpu swiftshader_indirect -memory 1536 -cores 2     > "$OUT/EMULATOR_LOG.txt" 2>&1 &
  EMU_PID=$!
  echo "$EMU_PID" > "$OUT/EMULATOR_PID.txt"

  READY=0
  for i in $(seq 1 900); do
    if ! kill -0 "$EMU_PID" >/dev/null 2>&1; then
      echo "P5_EMULATOR_DIED"
      tail -n 240 "$OUT/EMULATOR_LOG.txt" || true
      return 20
    fi
    STATE="$(adb get-state 2>/dev/null || true)"
    SDK="$(adb shell getprop ro.build.version.sdk 2>/dev/null | tr -d '\r' || true)"
    PM="$(adb shell pm path android 2>/dev/null | tr -d '\r' || true)"
    if [ "$STATE" = "device" ] && [ "$SDK" = "35" ] && printf '%s' "$PM" | grep -q '^package:'; then
      READY=1
      break
    fi
    sleep 2
  done
  [ "$READY" = "1" ] || { echo "P5_EMULATOR_READY_TIMEOUT"; return 21; }

  echo "P5_EMULATOR_DEVICE_READY"
  adb devices -l
  echo "sdk=$(adb shell getprop ro.build.version.sdk | tr -d '\r')"
  echo "qemu=$(adb shell getprop ro.kernel.qemu | tr -d '\r')"
  echo "sms=$(adb shell cmd package resolve-activity --brief -a android.intent.action.SENDTO -d smsto:0501234567 2>/dev/null | tr -d '\r' | tail -n 1 || true)"

  cd "$ROOT"
  export SOS_EXPECTED_SOURCE_SHA="$RC_SHA"
  bash ci/p5_gate_from_p4.sh "$INPUT" "$OUT"
}

set +e
run_p5
RC=$?
set -e

echo "$RC" > "$OUT/RUNTIME_EXIT_CODE.txt"
if [ "$RC" -eq 0 ]; then
  echo "result=PASS" > "$OUT/RUNTIME_STATUS.txt"
  echo "P5_RAILWAY_RUNTIME_PASS"
else
  echo "result=FAIL" > "$OUT/RUNTIME_STATUS.txt"
  echo "exit_code=$RC" >> "$OUT/RUNTIME_STATUS.txt"
  echo "P5_RAILWAY_RUNTIME_FAIL rc=$RC"
  adb devices -l > "$OUT/ADB_DEVICES.txt" 2>&1 || true
  adb logcat -d > "$OUT/FINAL_LOGCAT.txt" 2>&1 || true
fi

echo "Serving P5 evidence on port $PORT"
cd "$OUT"
exec python3 -m http.server "$PORT" --bind 0.0.0.0
