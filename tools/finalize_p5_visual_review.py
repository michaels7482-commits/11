#!/usr/bin/env python3
"""Finalize a hash-bound P5 visual review after explicit visual inspection.

This tool does not inspect images by itself. It only converts an already generated
REVIEW_REQUIRED sidecar to PASS when the caller explicitly attests that every
canonical visual criterion was inspected against the exact captured evidence.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

FILES = ("p5-final.png","p5-final.xml","p5-fallback.png","p5-fallback.xml","P5_VISUAL_STATE.txt")
CRITERIA = (
    "noTextClipping","noTextOverlap","noHiddenPrimaryActions",
    "trafficLightButtonsVisible","rtlHebrewReadable","darkModeUsable",
    "fallbackComposerReadable",
)

def fail(msg: str) -> None:
    raise SystemExit("P5_VISUAL_FINALIZE_FAIL: " + msg)

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("evidence_dir")
    ap.add_argument("--approve-after-visual-inspection", action="store_true")
    ap.add_argument("--review-notes", required=True)
    ns = ap.parse_args()

    if not ns.approve_after_visual_inspection:
        fail("explicit --approve-after-visual-inspection attestation is required")
    notes = ns.review_notes.strip()
    if len(notes) < 20:
        fail("review notes must describe the actual visual inspection")

    root = Path(ns.evidence_dir).resolve()
    receipt_path = root / "P5_RECEIPT.json"
    review_path = root / "P5_VISUAL_REVIEW.json"
    if not receipt_path.is_file() or not review_path.is_file():
        fail("receipt or visual-review template missing")

    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        review = json.loads(review_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid JSON: {exc}")

    if review.get("schemaVersion") != 1 or review.get("kind") != "SOS_P5_VISUAL_REVIEW":
        fail("unexpected visual-review schema/kind")
    if review.get("result") != "REVIEW_REQUIRED":
        fail("visual review is not in REVIEW_REQUIRED state")

    for key in ("sourceSha","apkSha256","startedUtc"):
        if review.get(key) != receipt.get(key):
            fail(f"review/receipt binding mismatch: {key}")

    receipt_sha = sha256(receipt_path)
    if review.get("p5ReceiptSha256") != receipt_sha:
        fail("receipt hash binding mismatch")

    expected = review.get("visualEvidence")
    if not isinstance(expected, dict):
        fail("visualEvidence map missing")
    for name in FILES:
        path = root / name
        if not path.is_file() or path.stat().st_size == 0:
            fail(f"visual evidence missing/empty: {name}")
        actual = sha256(path)
        if expected.get(name) != actual:
            fail(f"visual evidence changed since template creation: {name}")

    criteria = review.get("criteria")
    if not isinstance(criteria, dict) or set(criteria.keys()) != set(CRITERIA):
        fail("visual criteria set mismatch")
    if any(criteria.get(k) is not False for k in CRITERIA):
        fail("template criteria were already modified before finalization")

    review["criteria"] = {k: True for k in CRITERIA}
    review["result"] = "PASS"
    review["reviewNotes"] = notes
    review["reviewedUtc"] = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00","Z")
    review["reviewAttestation"] = "explicit_visual_inspection_completed"
    review_path.write_text(
        json.dumps(review, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"P5_VISUAL_REVIEW_FINALIZED output={review_path} sha256={sha256(review_path)}")

if __name__ == "__main__":
    main()
