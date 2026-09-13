#!/usr/bin/env bash
set -euo pipefail

# Canonical local mirror: static product/release gates live in preflight_all.py.
# Keep only runtime-adjacent PWA smoke here to avoid duplicated policy logic.
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" tools/preflight_all.py

# Local PWA smoke
pushd web >/dev/null
"$PYTHON_BIN" -m http.server 8765 >"${TMPDIR:-/tmp}/sos-pwa-http.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
sleep 2
curl --fail --silent http://127.0.0.1:8765/ | grep -q 'לא מחכים לקצה'
curl --fail --silent http://127.0.0.1:8765/ | grep -q 'הרמזור פונה רק לאנשים שלך'
curl --fail --silent http://127.0.0.1:8765/manifest.webmanifest | grep -q 'standalone'
curl --fail --silent http://127.0.0.1:8765/sw.js | grep -q "lo-mehakim-v3"
curl --fail --silent http://127.0.0.1:8765/sw.js | grep -q 'networkFirst'
curl --fail --silent http://127.0.0.1:8765/app.js | grep -q '"eran","name":"ער״ן","phone":"1201"'
! curl --fail --silent http://127.0.0.1:8765/app.js | grep -q 'halumbulance'
! curl --fail --silent http://127.0.0.1:8765/app.js | grep -q '02-6466466'
kill $pid 2>/dev/null || true
trap - EXIT
popd >/dev/null

echo 'PASS: canonical local preflight + network-first PWA smoke + pending-contact quarantine'
