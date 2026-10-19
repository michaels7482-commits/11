#!/usr/bin/env python3
"""P0 Source-First guard for the Ramzor Bulance visual approval/release process.

Non-destructive; Python standard library only. Requires physical source files.
Does not interpret a valid SHA as proof that the owner selected that photograph.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

LOCKED_3D_SHA256 = "d613c875c3c26aa9518791a06bff4c9e382e98bf928dcd0c8d363320bc54a187"
KNOWN_PHOTO_73_SHA256 = "f27cf96faaea7f91f7ec176b051482c1de26874360758bd90ed9724f553e7bee"
EXPECTED_LABEL = "רמזור בולנס"
COLOR_ORDER = ["red", "yellow", "green"]

def _sha256(path):
    with open(path, "rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def _png_size(path):
    with open(path, "rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError("Preview must be a real PNG with an IHDR header")
    return struct.unpack(">II", header[16:24])

def check(contract, anchor=None, photo=None, preview=None, release=False):
    issues = []
    if contract.get("product") != EXPECTED_LABEL: issues.append("Product name differs")
    if contract.get("traffic_light_order") != COLOR_ORDER: issues.append("Wrong lens order")
    if contract.get("siren") != "integrated_red_blue_3d": issues.append("Missing/changed original siren")
    if contract.get("layout") != "portrait_9_16": issues.append("Whole-screen portrait 9:16 required")
    if contract.get("language") != "he-IL" or contract.get("rtl") is not True:
        issues.append("Hebrew RTL required")
    if contract.get("visual_method") != "compose_verified_source_pixels":
        issues.append("AI/stock/fantasy/generative scenery is forbidden")
    if contract.get("source_anchor_sha256") != LOCKED_3D_SHA256:
        issues.append("Historical 3D visual baseline does not match")
    if contract.get("source_photo_sha256") != KNOWN_PHOTO_73_SHA256:
        issues.append("Referenced candidate photo bytes do not match")
    if contract.get("current_photo_selection") not in ("OWNER_APPROVED","DISPUTED"):
        issues.append("Owner-photo-selection status must be explicit")
    if contract.get("current_design_selection") not in ("OWNER_APPROVED","RECOVERED_UNAPPROVED"):
        issues.append("Owner-design-selection status must be explicit")
    for label,path,key in (("original 3D",anchor,LOCKED_3D_SHA256),
                           ("Kinneret candidate",photo,KNOWN_PHOTO_73_SHA256)):
        if not path or not Path(path).is_file():
            issues.append(f"{label}: original bytes missing")
        elif _sha256(path) != key:
            issues.append(f"{label}: original hash changed; STOP")
    if not preview or not Path(preview).is_file():
        issues.append("A rendered preview is required")
    else:
        try:
            w,h = _png_size(preview)
            if (w,h) != (1080,1920): issues.append(f"Invalid portrait canvas {w}x{h}")
        except Exception as e:
            issues.append(f"Invalid PNG: {e}")
    if release:
        if contract.get("current_photo_selection") != "OWNER_APPROVED":
            issues.append("BLOCK RELEASE: photo selection is not owner-approved")
        if contract.get("current_design_selection") != "OWNER_APPROVED":
            issues.append("BLOCK RELEASE: recovered 3D design not yet owner-approved")
        if contract.get("physical_android_verified") is not True:
            issues.append("BLOCK RELEASE: physical S22 tests absent")
    return issues

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--contract",required=True)
    p.add_argument("--anchor",required=True)
    p.add_argument("--photo",required=True)
    p.add_argument("--preview",required=True)
    p.add_argument("--release",action="store_true")
    a=p.parse_args()
    issues=check(json.loads(Path(a.contract).read_text(encoding="utf-8")),
                 a.anchor,a.photo,a.preview,a.release)
    for issue in issues: print("FAIL",issue)
    if issues: return 1
    print("PASS source hashes, product identity, 3D siren, RTL, 9:16 canvas")
    print("NOTE: preview check != pixel-for-pixel composition proof; manual review remains required.")
    return 0

if __name__ == "__main__": sys.exit(main())
