#!/usr/bin/env python3
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"app/src/main/AndroidManifest.xml"
CHANNELS=ROOT/"org-config/emergency-channels-he.json"
PRIVACY=ROOT/"docs/FINAL_VISUAL_RC_PRIVACY_PLAY_DELTA_HE.md"

FORBIDDEN_BASELINE=(
    "android.permission.INTERNET",
    "android.permission.ACCESS_COARSE_LOCATION",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.POST_NOTIFICATIONS",
)

def fail(msg):
    print(f"FINAL_VISUAL_BOUNDARY_FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)

def main():
    text=MANIFEST.read_text(encoding="utf-8")
    for perm in FORBIDDEN_BASELINE:
        if perm in text:
            fail(f"current baseline manifest prematurely contains {perm}")

    cfg=json.loads(CHANNELS.read_text(encoding="utf-8"))
    loc=cfg.get("redLocation") or {}
    if loc.get("redOnly") is not True:
        fail("planned location must remain RED-only")
    if loc.get("backgroundLocation") is not False:
        fail("planned location must forbid background tracking")
    if loc.get("userOptInDuringCalmSetupRequired") is not True:
        fail("planned location must require calm-setup opt-in")
    alert=cfg.get("appEmergencyAlert") or {}
    if alert.get("pairingRequired") is not True:
        fail("planned app alert must require pairing")
    if alert.get("recipientMustInstallApp") is not True:
        fail("planned app alert must require recipient app")

    p=PRIVACY.read_text(encoding="utf-8")
    required=(
        "Final Visual RC",
        "no ACCESS_BACKGROUND_LOCATION",
        "primary SOS never waits for GPS",
        "P4 -> P5 -> P6",
    )
    for needle in required:
        if needle not in p:
            fail(f"privacy/play delta missing boundary text: {needle}")

    print("FINAL_VISUAL_BOUNDARY_PASS: baseline permissions remain frozen; RED Push/location stay future-RC only")

if __name__=="__main__":
    main()
