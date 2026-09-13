#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / "buddy.yml").read_text(encoding="utf-8")

marker = "BUDDY_PROVIDER_STATUS=DEFER"
message = "BUDDY_PROVIDER_DEFER immutable container digest binding not verified; transition to next provider"
stop = "- exit 89"
assert_cmd = "- bash ci/assert_provider_checkout.sh"
build_cmd = "- bash ci/android_candidate_build.sh"

for token in (marker, message, stop, assert_cmd, build_cmd):
    if token not in text:
        raise SystemExit(f"BUDDY DEFER FAIL: missing fail-closed contract token: {token}")

if not (text.index(message) < text.index(stop) < text.index(assert_cmd) < text.index(build_cmd)):
    raise SystemExit("BUDDY DEFER FAIL: immutable-image stop must occur before any checkout/build command")

print("BUDDY DEFER PASS: provider cannot build SOS artifacts until immutable container provenance is verified")
