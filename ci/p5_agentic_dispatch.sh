#!/usr/bin/env bash
set -euo pipefail

# SOS P5 agentic dispatcher.
# Chooses a materially capable zero-cost executor without rebuilding/re-signing
# the immutable product APK. The concrete lane owns exact hash/receipt checks.

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-agentic}"
LOG="$OUT/P5_EXECUTOR_DECISION.txt"

fail() { echo "P5_AGENTIC_DISPATCH_FAIL: $*" >&2; exit 2; }
[ -n "$EVIDENCE" ] || fail "usage: $0 <p4-evidence-dir> [output-dir]"
EVIDENCE="$(cd "$EVIDENCE" && pwd)" || fail "P4 evidence directory missing"
mkdir -p "$OUT"

record() {
  printf '%s\n' "$*" | tee -a "$LOG"
}

: > "$LOG"
record "SOS_P5_AGENTIC_DISPATCH_BEGIN"
record "utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
record "host=$(uname -s 2>/dev/null || echo unknown)"
record "arch=$(uname -m 2>/dev/null || echo unknown)"

# Lane 1: an already-running adb emulator. This is the shortest and strongest
# local route because ci/p5_emulator_from_p4.sh already implements the full gate.
if command -v adb >/dev/null 2>&1; then
  adb start-server >/dev/null 2>&1 || true
  ONLINE=()
  while IFS= read -r serial; do
    [ -n "$serial" ] && ONLINE+=("$serial")
  done < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
  EMULATORS=()
  for serial in "${ONLINE[@]}"; do
    qemu="$(adb -s "$serial" shell getprop ro.kernel.qemu 2>/dev/null | tr -d '\r' || true)"
    if [ "$qemu" = "1" ]; then EMULATORS+=("$serial"); fi
  done
  if [ "${#EMULATORS[@]}" -eq 1 ]; then
    export ANDROID_SERIAL="${EMULATORS[0]}"
    record "executor=ADB_EMULATOR"
    record "serial=$ANDROID_SERIAL"
    exec bash "$ROOT/ci/p5_emulator_from_p4.sh" "$EVIDENCE" "$OUT/adb-emulator"
  fi
  record "adb_online=${#ONLINE[@]}"
  record "adb_emulators=${#EMULATORS[@]}"
else
  record "adb=missing"
fi

# Lane 2: official Android CLI can create/start an emulator on supported
# non-Windows hosts. On Windows the android emulator command is currently
# disabled; a pre-started Android Studio emulator would already have matched lane 1.
if command -v android >/dev/null 2>&1; then
  record "android_cli=present"
  HOST="$(uname -s 2>/dev/null || true)"
  case "$HOST" in
    MINGW*|MSYS*|CYGWIN*)
      record "android_cli_emulator=skipped_windows_known_limit"
      ;;
    *)
      # Reuse medium_phone if present; otherwise make one attempt to create it.
      LIST="$(android emulator list 2>&1 || true)"
      record "android_cli_emulator_list_observed=1"
      if ! printf '%s\n' "$LIST" | grep -q 'medium_phone'; then
        record "android_cli_emulator_create=attempt"
        android emulator create --profile=medium_phone >>"$LOG" 2>&1 || record "android_cli_emulator_create=failed"
      fi
      if android emulator list 2>&1 | grep -q 'medium_phone'; then
        record "android_cli_emulator_start=attempt"
        android emulator start medium_phone >>"$LOG" 2>&1 &
        starter_pid=$!
        # Give adb a bounded period to observe a fully booted emulator.
        for _ in $(seq 1 90); do
          sleep 2
          if command -v adb >/dev/null 2>&1; then
            CANDIDATES=()
            while IFS= read -r serial; do
              [ -n "$serial" ] && CANDIDATES+=("$serial")
            done < <(adb devices | awk 'NR>1 && $2=="device" {print $1}')
            for serial in "${CANDIDATES[@]}"; do
              qemu="$(adb -s "$serial" shell getprop ro.kernel.qemu 2>/dev/null | tr -d '\r' || true)"
              boot="$(adb -s "$serial" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
              if [ "$qemu" = "1" ] && [ "$boot" = "1" ]; then
                export ANDROID_SERIAL="$serial"
                record "executor=ANDROID_CLI_EMULATOR"
                record "serial=$ANDROID_SERIAL"
                exec bash "$ROOT/ci/p5_emulator_from_p4.sh" "$EVIDENCE" "$OUT/android-cli-emulator"
              fi
            done
          fi
        done
        kill "$starter_pid" >/dev/null 2>&1 || true
        record "android_cli_emulator_start=no_booted_adb_target"
      fi
      ;;
  esac
else
  record "android_cli=missing"
fi

# Lane 3: Firebase Test Lab strict Robo. The runner independently checks:
# current RC binding, exact APK hash, --no-resign, active auth, and billing-disabled
# zero-cost policy before submitting the matrix.
if command -v gcloud >/dev/null 2>&1; then
  ACCOUNT="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -n 1 || true)"
  PROJECT="${SOS_FIREBASE_PROJECT:-$(gcloud config get-value project 2>/dev/null || true)}"
  PROJECT="$(printf '%s' "$PROJECT" | tr -d '\r\n')"
  if [ -n "$ACCOUNT" ] && [ -n "$PROJECT" ] && [ "$PROJECT" != "(unset)" ]; then
    BILLING="$(gcloud billing projects describe "$PROJECT" --format='value(billingEnabled)' 2>/dev/null || true)"
    if [ "$BILLING" = "False" ] || [ "$BILLING" = "false" ] || [ "$BILLING" = "FALSE" ]; then
      record "executor=FIREBASE_TEST_LAB_ROBO"
      record "project=$PROJECT"
      export SOS_FIREBASE_PROJECT="$PROJECT"
      exec bash "$ROOT/ci/p5_firebase_robo_from_p4.sh" "$EVIDENCE" "$OUT/firebase"
    fi
    record "firebase=auth_present_but_billing_not_verified_disabled"
  else
    record "firebase=missing_active_auth_or_project"
  fi
else
  record "gcloud=missing"
fi

record "result=NO_CAPABLE_EXECUTOR_DISCOVERED"
record "next=attach an already-authorized emulator/device surface; do not rebuild P4 or retry a known infrastructure failure"
exit 4
