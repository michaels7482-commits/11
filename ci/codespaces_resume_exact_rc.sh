#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

need() { command -v "$1" >/dev/null 2>&1 || { echo "CODESPACES_RESUME_FAIL: required command missing: $1" >&2; exit 2; }; }
need git
need python3

TRUTH_A="$ROOT/docs/EXECUTION_PRIORITY.md"
TRUTH_B="$ROOT/docs/SOS_RELEASE_TRUTH_HE.md"
[ -s "$TRUTH_A" ] || { echo "CODESPACES_RESUME_FAIL: missing $TRUTH_A" >&2; exit 3; }
[ -s "$TRUTH_B" ] || { echo "CODESPACES_RESUME_FAIL: missing $TRUTH_B" >&2; exit 4; }

readarray -t RC_DATA < <(python3 - "$TRUTH_A" "$TRUTH_B" <<'PY'
import re, sys
vals=[]
for p in sys.argv[1:]:
    text=open(p, encoding='utf-8').read()
    m=re.search(r'(build/sos-rc-[0-9-]+-([0-9a-f]{40}))', text)
    if not m:
        raise SystemExit(2)
    vals.append((m.group(1), m.group(2)))
if vals[0] != vals[1]:
    raise SystemExit(3)
print(vals[0][0])
print(vals[0][1])
PY
)
[ "${#RC_DATA[@]}" -eq 2 ] || { echo "CODESPACES_RESUME_FAIL: dual-SoT resolution failed" >&2; exit 5; }
RC_REF="${RC_DATA[0]}"
RC_SHA="${RC_DATA[1]}"

PASS_REF="refs/heads/artifacts/sos-codespaces-$RC_SHA"
FAIL_GLOB="refs/heads/evidence/sos-codespaces-failure-$RC_SHA-*"

if git ls-remote --exit-code --heads origin "$PASS_REF" >/dev/null 2>&1; then
  echo "CODESPACES_RESUME_NOOP: immutable PASS evidence already exists for $RC_SHA"
  exit 0
fi

FAILS="$(git ls-remote --heads origin "$FAIL_GLOB" 2>/dev/null || true)"
if [ -n "$FAILS" ]; then
  echo "CODESPACES_RESUME_NOOP: diagnostic FAIL evidence already exists for $RC_SHA; root-cause required before retry"
  printf '%s\n' "$FAILS"
  exit 0
fi

LOCK_ROOT="${HOME}/.cache"
mkdir -p "$LOCK_ROOT"
LOCK="$LOCK_ROOT/sos-codespaces-$RC_SHA.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "CODESPACES_RESUME_NOOP: bootstrap already active for $RC_SHA"
  exit 0
fi
trap 'rmdir "$LOCK" >/dev/null 2>&1 || true' EXIT

echo "CODESPACES_RESUME_EXECUTE: no PASS/FAIL evidence exists; starting exact-RC bootstrap for $RC_REF / $RC_SHA"
exec bash "$ROOT/ci/codespaces_exact_rc_bootstrap.sh"
