#!/usr/bin/env bash
set -euo pipefail

RECEIPT="${1:-}"
[ -n "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt path required" >&2; exit 2; }
[ -s "$RECEIPT" ] || { echo "P5_RECEIPT_CONTRACT_FAIL: receipt missing/empty" >&2; exit 3; }

python3 - "$RECEIPT" <<'PY'
import json, re, sys
p=sys.argv[1]
with open(p, encoding='utf-8') as f:
    r=json.load(f)
if r.get('result') != 'PASS':
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: result != PASS')
if r.get('p5Pass') is not True:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: p5Pass != true')
h=r.get('apkSha256') or r.get('p4ApkSha256')
if not isinstance(h,str) or re.fullmatch(r'[0-9a-f]{64}', h) is None:
    raise SystemExit('P5_RECEIPT_CONTRACT_FAIL: apkSha256 binding missing/invalid')
print(f'P5_RECEIPT_CONTRACT_PASS apk_sha256={h}')
PY
