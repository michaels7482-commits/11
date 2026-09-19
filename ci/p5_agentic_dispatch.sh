#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-agentic}"
[ -n "$EVIDENCE" ] || { echo "P5_AGENTIC_DISPATCH_FAIL: usage: $0 <p4-evidence-dir> [output-dir]" >&2; exit 2; }
echo "P5_AGENTIC_DISPATCH_CANONICAL_ONLY: no alternate receipt authority; delegating to ci/p5_emulator_from_p4.sh" >&2
exec bash "$ROOT/ci/p5_emulator_from_p4.sh" "$EVIDENCE" "$OUT"
