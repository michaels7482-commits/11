#!/usr/bin/env bash
set -euo pipefail
echo "P5_ROUTE_LEGACY_RETIRED: partial route receipts are not P5 authority." >&2
echo "Use ci/p5_emulator_from_p4.sh; it covers launcher, persistence, RED target, denied-permission fallback, accessibility, permissions and crash evidence in one atomic receipt." >&2
exit 2
