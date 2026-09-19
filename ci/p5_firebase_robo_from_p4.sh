#!/usr/bin/env bash
set -euo pipefail
echo "P5_FIREBASE_ROBO_RETIRED: Robo alone cannot satisfy the current atomic P5 receipt contract (exact installed APK + exact denied-permission fallback identity)." >&2
echo "A future Firebase lane must use an instrumentation/probe path and still pass ci/p5_receipt_contract_check.sh. No P5 PASS is emitted here." >&2
exit 2
