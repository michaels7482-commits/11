#!/usr/bin/env bash
set -euo pipefail

fail() {
  printf 'FLOOT_P4_CAPABILITY_FAIL=%s\n' "$1" >&2
  exit "${2:-70}"
}

warn() {
  printf 'FLOOT_P4_CAPABILITY_WARN=%s\n' "$1"
}

command -v uname >/dev/null 2>&1 || fail "UNAME_MISSING" 71
ARCH="$(uname -m 2>/dev/null || true)"
case "$ARCH" in
  x86_64|amd64) ;;
  *) fail "ARCH_NOT_X86_64:$ARCH" 72 ;;
esac
printf 'arch=%s\n' "$ARCH"

command -v git >/dev/null 2>&1 || fail "GIT_MISSING" 73
command -v python3 >/dev/null 2>&1 || fail "PYTHON3_MISSING" 74

PY_VER="$(python3 - <<'PY'
import sys
print("{}.{}".format(sys.version_info[0], sys.version_info[1]))
raise SystemExit(0 if sys.version_info >= (3, 8) else 1)
PY
)" || fail "PYTHON_TOO_OLD:${PY_VER:-unknown}" 75
printf 'python=%s\n' "$PY_VER"
printf 'git=%s\n' "$(git --version | head -n1)"

DISK_KB="$(df -Pk "${TMPDIR:-/tmp}" | awk 'NR==2 {print $4}')"
case "$DISK_KB" in
  ''|*[!0-9]*) fail "DISK_PROBE_FAILED" 76 ;;
esac
DISK_MB=$((DISK_KB / 1024))
printf 'disk_free_mb=%s\n' "$DISK_MB"
[ "$DISK_MB" -ge 6144 ] || fail "DISK_LT_6GB:$DISK_MB" 77
[ "$DISK_MB" -ge 12288 ] || warn "DISK_BELOW_PREFERRED_12GB:$DISK_MB"

MEM_KB="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || true)"
if [ -n "$MEM_KB" ] && [ "$MEM_KB" -ge 1 ] 2>/dev/null; then
  MEM_MB=$((MEM_KB / 1024))
  printf 'memory_total_mb=%s\n' "$MEM_MB"
  [ "$MEM_MB" -ge 3072 ] || fail "MEMORY_LT_3GB:$MEM_MB" 78
  [ "$MEM_MB" -ge 6144 ] || warn "MEMORY_BELOW_PREFERRED_6GB:$MEM_MB"
else
  warn "MEMORY_PROBE_UNAVAILABLE"
fi

DOCKER_OK=0
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  DOCKER_OK=1
  printf 'docker=available\n'
else
  printf 'docker=unavailable\n'
fi

JAVA_OK=0
JAVA_MAJOR=""
if command -v java >/dev/null 2>&1; then
  JAVA_LINE="$(java -version 2>&1 | head -n1 || true)"
  JAVA_MAJOR="$(printf '%s' "$JAVA_LINE" | sed -E 's/.*version "([0-9]+).*/\1/' 2>/dev/null || true)"
  if [ "$JAVA_MAJOR" = "17" ]; then
    JAVA_OK=1
  fi
  printf 'java_line=%s\n' "$JAVA_LINE"
else
  printf 'java_line=missing\n'
fi

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
LOCAL_SDK_OK=0
if [ -n "$SDK_ROOT" ]    && [ -f "$SDK_ROOT/platforms/android-36/android.jar" ]    && [ -x "$SDK_ROOT/build-tools/36.0.0/aapt2" ]    && [ -x "$SDK_ROOT/build-tools/36.0.0/zipalign" ]    && [ -x "$SDK_ROOT/build-tools/36.0.0/apksigner" ]; then
  LOCAL_SDK_OK=1
fi
printf 'android_sdk_root=%s\n' "${SDK_ROOT:-missing}"
printf 'local_android36_buildtools36=%s\n' "$LOCAL_SDK_OK"

if [ "$DOCKER_OK" -eq 1 ]; then
  printf 'executor_mode=docker\n'
elif [ "$JAVA_OK" -eq 1 ] && [ "$LOCAL_SDK_OK" -eq 1 ]; then
  printf 'executor_mode=local_sdk\n'
else
  fail "NO_CANONICAL_ANDROID_EXECUTOR:docker=$DOCKER_OK,java17=$JAVA_OK,sdk36=$LOCAL_SDK_OK" 79
fi

if command -v curl >/dev/null 2>&1; then
  HTTP_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 10 https://ghcr.io/v2/ || true)"
  printf 'ghcr_https_code=%s\n' "${HTTP_CODE:-000}"
else
  warn "CURL_MISSING"
fi

printf 'FLOOT_P4_CAPABILITY_PASS=1\n'
