#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

EVIDENCE="${1:-}"
OUT="${2:-$ROOT/dist/p5-emulator}"
[ -n "$EVIDENCE" ] || { echo "P5_GATE_FAIL: usage: $0 <p4-evidence-dir> [output-dir]" >&2; exit 2; }
EVIDENCE="$(cd "$EVIDENCE" && pwd)"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

# Run the launcher-bound, hash-bound emulator acceptance. It never rebuilds product source.
bash ci/p5_emulator_acceptance_v2.sh "$EVIDENCE" "$OUT"

# Resolve the same APK named by the independent P4 receipt; do not rebuild or substitute.
APK_NAME="$(python3 - "$EVIDENCE/P4_INDEPENDENT_RECEIPT.json" <<'PY'
import json, sys
x=json.load(open(sys.argv[1], encoding='utf-8'))
apk=x.get('apk') or {}
name=apk.get('file')
if not isinstance(name,str) or not name.endswith('.apk'):
    raise SystemExit('P5_GATE_FAIL: independent P4 receipt APK filename missing')
print(name)
PY
)"
APK="$EVIDENCE/$APK_NAME"
[ -s "$APK" ] || { echo "P5_GATE_FAIL: P4 APK missing after P5: $APK" >&2; exit 3; }

python3 tools/normalize_p5_receipt.py --p5-dir "$OUT" --apk "$APK" --out "$OUT/P5_RECEIPT.json"
bash ci/p5_receipt_contract_check.sh "$OUT/P5_RECEIPT.json"

echo "P5_GATE_PASS receipt=$OUT/P5_RECEIPT.json apk=$APK no_rebuild=1"
