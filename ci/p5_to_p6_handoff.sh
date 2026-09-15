#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

P5_RECEIPT="${1:-${SOS_P5_RECEIPT:-}}"
P4_APK="${2:-${SOS_P4_APK:-}}"

[ -n "$P5_RECEIPT" ] || { echo "P5_TO_P6_FAIL: P5 receipt required" >&2; exit 2; }
[ -n "$P4_APK" ] || { echo "P5_TO_P6_FAIL: P4 APK required" >&2; exit 3; }

bash ci/p5_receipt_contract_check.sh "$P5_RECEIPT"
exec bash ci/p6_physical_from_p5.sh "$P5_RECEIPT" "$P4_APK"
