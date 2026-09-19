#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
STATE="$ROOT/docs/SOS_RC_STATE.json"
[ -s "$STATE" ] || { echo 'CODESPACES_GATE_FAIL: missing SOS_RC_STATE.json' >&2; exit 2; }
STATUS="$(python3 - "$STATE" <<'PY'
import json,sys
s=json.load(open(sys.argv[1],encoding='utf-8'))
print(s.get('status','UNKNOWN'))
PY
)"
case "$STATUS" in
  P4_PASS_P5_OPEN)
    exec bash "$ROOT/ci/codespaces_p5_from_p4.sh"
    ;;
  FROZEN_ACCEPTED_P4_OPEN)
    exec bash "$ROOT/ci/codespaces_resume_exact_rc.sh"
    ;;
  P5_PASS_P6_OPEN|P6_PASS|RELEASE_READY)
    echo "CODESPACES_GATE_NOOP: status=$STATUS"
    exit 0
    ;;
  *)
    echo "CODESPACES_GATE_FAIL: unsupported release state: $STATUS" >&2
    exit 3
    ;;
esac
