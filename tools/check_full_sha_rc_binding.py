#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / "ci/assert_provider_checkout.sh").read_text(encoding="utf-8")

required = (
    r"([0-9a-f]{40})$",
    "frozen RC branch must end with the full 40-character source SHA",
    "full_sha_rc_binding=PASS",
)
for needle in required:
    if needle not in text:
        raise SystemExit(f"FULL_SHA_RC_BINDING FAIL: missing invariant: {needle}")

forbidden = (
    "{7,40}",
    "7-40 char SHA prefix",
    '"$HEAD_SHA" != "$RC_PREFIX"*',
)
for needle in forbidden:
    if needle in text:
        raise SystemExit(f"FULL_SHA_RC_BINDING FAIL: legacy prefix binding remains: {needle}")

print("FULL_SHA_RC_BINDING PASS: frozen SOS RC refs require exact 40-character SHA identity")
